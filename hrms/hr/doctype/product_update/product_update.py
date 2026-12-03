# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

import re
import subprocess
from itertools import groupby

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_days, formatdate, getdate, nowdate

COMING_SOON_STATUSES = ("In Progress", "Planned")

# Conventional-commit prefixes that are worth telling users about, and the type each one maps to.
# chore/ci/docs/style/refactor/test/build commits are internal and never imported.
COMMIT_TYPES = {
	"feat": "New Feature",
	"fix": "Bug Fix",
	"perf": "Improvement",
}

COMMIT_SUBJECT_RE = re.compile(r"^(?P<kind>[a-z]+)(?:\((?P<scope>[^)]*)\))?!?:\s*(?P<subject>.+)$")

# Map common conventional-commit scopes onto the Area shown on the page.
SCOPE_AREAS = {
	"attendance": "Attendance & Shifts",
	"checkin": "Attendance & Shifts",
	"shift": "Attendance & Shifts",
	"roster": "Attendance & Shifts",
	"leave": "Leave",
	"leaves": "Leave",
	"expense": "Expenses & Advances",
	"expenses": "Expenses & Advances",
	"expense_claim": "Expenses & Advances",
	"advance": "Expenses & Advances",
	"payroll": "Payroll",
	"salary": "Payroll",
	"salary_slip": "Payroll",
	"tax": "Payroll",
	"recruitment": "Recruitment",
	"job": "Recruitment",
	"appraisal": "Performance",
	"performance": "Performance",
	"pwa": "Employee App",
	"frontend": "Employee App",
	"mobile": "Employee App",
	"hr_documents": "HR Documents",
	"documents": "HR Documents",
}

# On the very first import, look back this many days instead of importing the whole history.
FIRST_IMPORT_LOOKBACK_DAYS = 30


class ProductUpdate(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		area: DF.Literal[
			"",
			"General",
			"Employee App",
			"Attendance & Shifts",
			"Leave",
			"Expenses & Advances",
			"Payroll",
			"Recruitment",
			"Performance",
			"HR Documents",
		]
		description: DF.TextEditor | None
		expected_by: DF.Data | None
		published: DF.Check
		release_date: DF.Date | None
		source_commit: DF.Data | None
		source_message: DF.SmallText | None
		status: DF.Literal["Released", "In Progress", "Planned"]
		title: DF.Data
		update_type: DF.Literal["New Feature", "Improvement", "Bug Fix"]
		version: DF.Data | None
	# end: auto-generated types

	def validate(self):
		if self.status == "Released":
			self.expected_by = None
			if not self.release_date:
				self.release_date = nowdate()
		else:
			# Something that has not shipped yet has no release date or version.
			self.release_date = None
			self.version = None


# --------------------------------------------------------------------------------------
# Data for the What's New page
# --------------------------------------------------------------------------------------


def get_whats_new_context() -> dict:
	"""Published entries, split into released (grouped by month) and coming soon."""
	fields = [
		"name",
		"title",
		"update_type",
		"status",
		"release_date",
		"version",
		"expected_by",
		"area",
		"description",
	]

	released = frappe.get_all(
		"Product Update",
		filters={"published": 1, "status": "Released"},
		fields=fields,
		order_by="release_date desc, creation desc",
	)
	coming_soon = frappe.get_all(
		"Product Update",
		filters={"published": 1, "status": ("in", COMING_SOON_STATUSES)},
		fields=fields,
		order_by="creation asc",
	)
	# In Progress before Planned; within each, oldest first so long-promised items stay on top
	coming_soon.sort(key=lambda d: COMING_SOON_STATUSES.index(d.status))

	groups = []
	for month, entries in groupby(released, key=lambda d: getdate(d.release_date).strftime("%Y-%m")):
		entries = list(entries)
		groups.append(
			{
				"key": month,
				"label": formatdate(entries[0].release_date, "MMMM yyyy"),
				"entries": entries,
			}
		)

	counts = {t: 0 for t in ("New Feature", "Improvement", "Bug Fix")}
	for entry in released:
		counts[entry.update_type] = counts.get(entry.update_type, 0) + 1

	return {
		"release_groups": groups,
		"coming_soon": coming_soon,
		"counts": counts,
		"latest_release_date": released[0].release_date if released else None,
	}


# --------------------------------------------------------------------------------------
# Importing entries from git
# --------------------------------------------------------------------------------------


def parse_commit_subject(subject: str) -> dict | None:
	"""Turn a conventional-commit subject into Product Update fields, or None to skip it."""
	match = COMMIT_SUBJECT_RE.match((subject or "").strip())
	if not match:
		return None

	update_type = COMMIT_TYPES.get(match["kind"])
	if not update_type:
		return None

	text = match["subject"].strip().rstrip(".")
	# Drop a trailing GitHub PR reference such as "(#5609)"
	text = re.sub(r"\s*\(#\d+\)$", "", text)
	if not text:
		return None

	scope = (match["scope"] or "").strip().lower()
	# A "fix(docker)" or "feat(ci)" commit is about the dev setup, not the product
	if scope in ("docker", "ci", "deps", "dev", "release", "tests", "test"):
		return None

	return {
		"title": text[0].upper() + text[1:],
		"update_type": update_type,
		"area": SCOPE_AREAS.get(scope, "General"),
	}


def get_app_repo_path(app: str = "hrms") -> str:
	return frappe.get_app_path(app, "..")


def get_last_imported_commit_date() -> str | None:
	"""Release date of the most recently imported commit, used as the start of the next import."""
	return frappe.db.get_value(
		"Product Update",
		{"source_commit": ("is", "set")},
		"release_date",
		order_by="release_date desc",
	)


def read_git_log(repo_path: str, since: str | None = None) -> list[dict]:
	"""Non-merge commits in repo_path, newest first."""
	sep = "\x1f"
	cmd = ["git", "-C", repo_path, "log", "--no-merges", f"--format=%H{sep}%cs{sep}%s"]
	if since:
		cmd.append(f"--since={since}")

	output = subprocess.run(cmd, capture_output=True, text=True, check=True).stdout
	commits = []
	for line in output.splitlines():
		parts = line.split(sep, 2)
		if len(parts) == 3:
			commits.append({"sha": parts[0], "date": parts[1], "subject": parts[2]})
	return commits


def import_from_git(
	since: str | None = None, publish: bool = False, app: str = "hrms", dry_run: bool = False
) -> list[dict]:
	"""Create a Product Update for every new feat/fix/perf commit.

	Entries are created unpublished unless publish=True, so an admin can reword
	developer-facing commit messages before users see them. Commits that were
	already imported are skipped, so this is safe to run repeatedly.
	"""
	if not since:
		last = get_last_imported_commit_date()
		since = str(last) if last else add_days(nowdate(), -FIRST_IMPORT_LOOKBACK_DAYS)

	commits = read_git_log(get_app_repo_path(app), since=since)
	already_imported = set(
		frappe.get_all(
			"Product Update",
			filters={"source_commit": ("in", [c["sha"] for c in commits] or [""])},
			pluck="source_commit",
		)
	)

	created = []
	for commit in reversed(commits):  # oldest first, so creation order follows history
		if commit["sha"] in already_imported:
			continue
		fields = parse_commit_subject(commit["subject"])
		if not fields:
			continue

		entry = {
			**fields,
			"status": "Released",
			"release_date": commit["date"],
			"published": 1 if publish else 0,
			"source_commit": commit["sha"],
			"source_message": commit["subject"],
		}
		created.append(entry)
		if not dry_run:
			frappe.get_doc({"doctype": "Product Update", **entry}).insert(ignore_permissions=True)

	return created


def import_from_git_after_migrate():
	"""after_migrate hook: pick up commits shipped by this deploy as drafts.

	Never blocks a migrate: a production install without a git checkout just skips.
	Set `skip_product_update_import: 1` in site config to turn it off.
	"""
	if frappe.conf.get("skip_product_update_import"):
		return
	try:
		created = import_from_git()
		if created:
			frappe.db.commit()  # nosemgrep
			print(_("Imported {0} draft Product Update(s) from git").format(len(created)))
	except Exception:
		frappe.db.rollback()
		frappe.log_error(title=_("Product Update import from git failed"))
