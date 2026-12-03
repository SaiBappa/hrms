# Copyright (c) 2026, Ahmed Shafeez and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, cstr, today

from hrms.hr_documents.doctype.hr_policy.hr_policy import text_hash
from hrms.hr_documents.job_descriptions.acknowledgement import sync_jd

CONTENT_FIELDS = (
	"purpose",
	"responsibilities",
	"kpis",
	"authority",
	"qualifications",
	"skills",
	"working_conditions",
	"infosec_responsibilities",
	"reports_to",
	"direct_reports",
	"location",
	"employment_category",
	"department",
)
OPEN_STATES = ("Draft", "HR Review", "Department Head Review")


class JobDescription(Document):
	def autoname(self):
		abbr = frappe.get_cached_value("Company", self.company, "abbr")
		self.name = f"{self.designation} v{self.version} - {abbr}"

	def before_insert(self):
		latest = frappe.get_all(
			"Job Description",
			filters={"company": self.company, "designation": self.designation},
			fields=["name", "version"],
			order_by="version desc",
			limit=1,
		)
		self.version = (latest[0].version if latest else 0) + 1
		self.previous_version = latest[0].name if latest else None
		self.status = "Draft"
		for field in ("approved_by", "approved_on", "effective_date", "current_round", "round_started_on"):
			self.set(field, None)
		if not self.skills:
			self.skills = designation_skills_html(self.designation)

	def validate(self):
		self.validate_single_open_version()
		self.protect_approved_content()
		if self.status in ("Department Head Review", "Approved"):
			self.validate_complete()
		if self.status == "Approved" and self.has_value_changed("status"):
			self.approved_by = frappe.session.user
			self.approved_on = today()
			self.effective_date = today()
			self.current_round = f"v{self.version}"
			self.round_started_on = today()
			self.content_hash = self.get_content_hash()

	def on_update(self):
		if self.status == "Approved" and self.has_value_changed("status"):
			self.supersede_older_versions()
			sync_jd(self)
		elif self.status == "Approved":
			sync_jd(self)  # e.g. "Employees Must Acknowledge" switched on

	# ------------------------------------------------------------------

	def get_content_hash(self) -> str:
		levels = [
			(
				r.employee_grade,
				r.level_title,
				r.extra_responsibilities,
				r.extra_authority,
				r.extra_requirements,
			)
			for r in self.levels
		]
		return text_hash(*[cstr(self.get(f)) for f in CONTENT_FIELDS], cstr(levels))

	def validate_single_open_version(self):
		if self.status not in OPEN_STATES:
			return
		other = frappe.db.get_value(
			"Job Description",
			{
				"company": self.company,
				"designation": self.designation,
				"status": ("in", OPEN_STATES),
				"name": ("!=", self.name),
			},
		)
		if other:
			frappe.throw(
				_(
					"{0} is already being drafted or reviewed for this designation. Continue with that one."
				).format(frappe.get_desk_link("Job Description", other)),
				title=_("Draft Already Exists"),
			)

	def protect_approved_content(self):
		before = self.get_doc_before_save()
		if not before or before.status not in ("Approved", "Superseded"):
			return
		if self.get_content_hash() != (before.content_hash or self.get_content_hash()):
			frappe.throw(
				_("An approved job description cannot be edited. Use New Version to change it."),
				title=_("Job Description Is Approved"),
			)

	def validate_complete(self):
		missing = [
			self.meta.get_label(f)
			for f in ("purpose", "responsibilities", "qualifications")
			if not cstr(self.get(f)).strip()
		]
		if missing:
			frappe.throw(
				_("Fill in {0} before sending this job description on.").format(", ".join(missing)),
				title=_("Job Description Incomplete"),
			)
		grades = [r.employee_grade for r in self.levels]
		if len(grades) != len(set(grades)):
			frappe.throw(_("Each Employee Grade can appear only once in Levels."))

	def supersede_older_versions(self):
		for name in frappe.get_all(
			"Job Description",
			filters={
				"company": self.company,
				"designation": self.designation,
				"status": "Approved",
				"name": ("!=", self.name),
			},
			pluck="name",
		):
			frappe.db.set_value("Job Description", name, "status", "Superseded")


def designation_skills(designation: str | None) -> list[str]:
	if not designation or not frappe.get_meta("Designation").has_field("skills"):
		return []
	return frappe.get_all(
		"Designation Skill",
		filters={"parent": designation, "parenttype": "Designation"},
		pluck="skill",
		order_by="idx asc",
	)


def designation_skills_html(designation: str | None) -> str:
	skills = designation_skills(designation)
	if not skills:
		return ""
	return "<ul>" + "".join(f"<li>{frappe.utils.escape_html(s)}</li>" for s in skills) + "</ul>"


@frappe.whitelist()
def make_new_version(source_name: str) -> str:
	source = frappe.get_doc("Job Description", source_name)
	source.check_permission("read")
	frappe.has_permission("Job Description", "create", throw=True)
	if source.status not in ("Approved", "Superseded"):
		frappe.throw(_("Only an approved job description needs a new version. Edit this one instead."))
	doc = frappe.copy_doc(source)
	doc.update({"ai_generated": 0, "ai_draft_request": None, "ai_notes": None, "content_hash": None})
	doc.insert()
	return doc.name


@frappe.whitelist()
def get_compliance(name: str) -> dict:
	frappe.has_permission("Job Description", "read", doc=name, throw=True)
	jd = frappe.get_doc("Job Description", name)
	if not jd.current_round:
		return {}
	rows = frappe.get_all(
		"Document Acknowledgement",
		filters={"document_type": "Job Description", "document_name": name, "round": jd.current_round},
		fields=["status", "count(name) as count"],
		group_by="status",
	)
	counts = {r.status: cint(r.count) for r in rows}
	return {
		"round": jd.current_round,
		"required": sum(v for k, v in counts.items() if k != "Superseded"),
		"acknowledged": counts.get("Acknowledged", 0),
		"pending": counts.get("Pending", 0),
		"overdue": counts.get("Overdue", 0),
	}
