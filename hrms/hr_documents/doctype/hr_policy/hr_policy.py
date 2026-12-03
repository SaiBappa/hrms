# Copyright (c) 2026, Ahmed Shafeez and contributors
# For license information, please see license.txt

import hashlib

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_years, cstr, getdate, today

from hrms.hr_documents.policies.acknowledgement import start_round, sync_policy

LOCKED_FIELDS = ("body", "title", "summary")


def text_hash(*parts: str | None) -> str:
	return hashlib.sha256("\x1f".join(cstr(p) for p in parts).encode()).hexdigest()


class HRPolicy(Document):
	def autoname(self):
		abbr = frappe.get_cached_value("Company", self.company, "abbr")
		self.name = f"{self.policy_code}-{abbr}"

	def validate(self):
		self.validate_unique_code()
		self.protect_published_text()
		if self.status == "Published":
			self.validate_ready_to_publish()
			self.prepare_publication()

	def on_update(self):
		before = self.get_doc_before_save()
		was = before.status if before else None
		if self.status == "Published" and self.flags.new_version:
			start_round(self, f"v{self.version}")
		elif self.status == "Published":
			# Republished unchanged, or Applies To / acknowledgement settings changed.
			sync_policy(self)
		elif self.status == "Retired" and was != "Retired":
			sync_policy(self)  # supersedes every open acknowledgement

	# ------------------------------------------------------------------

	def validate_unique_code(self):
		duplicate = frappe.db.get_value(
			"HR Policy",
			{"company": self.company, "policy_code": self.policy_code, "name": ("!=", self.name)},
		)
		if duplicate:
			frappe.throw(
				_("Policy code {0} is already used by {1}.").format(
					frappe.bold(self.policy_code), frappe.get_desk_link("HR Policy", duplicate)
				)
			)

	def protect_published_text(self):
		"""A published policy is changed through Start Review, so every change gets approved and versioned."""
		before = self.get_doc_before_save()
		if not before or before.status != "Published" or self.status != "Published":
			return
		changed = [self.meta.get_label(f) for f in LOCKED_FIELDS if cstr(before.get(f)) != cstr(self.get(f))]
		if changed:
			frappe.throw(
				_(
					"{0} cannot be edited while the policy is published. Use Actions → Start Review first."
				).format(", ".join(changed)),
				title=_("Policy Is Published"),
			)

	def validate_ready_to_publish(self):
		if not self.applies_to:
			frappe.throw(
				_("Choose who this policy applies to (All, or specific departments, designations or roles)."),
				title=_("Applies To Missing"),
			)

	def prepare_publication(self):
		before = self.get_doc_before_save()
		if before and before.status == "Published":
			return  # saving an already-published policy (e.g. Applies To changed)

		current = text_hash(self.title, self.summary, self.body)
		if current != self.published_hash or not self.version:
			self.version = (self.version or 0) + 1
			self.published_hash = current
			self.effective_date = (
				today() if not self.effective_date or self.version > 1 else self.effective_date
			)
			self.flags.new_version = True
		self.published_on = today()
		if not self.next_review_date or getdate(self.next_review_date) <= getdate(today()):
			self.next_review_date = add_years(today(), 1)


@frappe.whitelist()
def get_compliance(name: str) -> dict:
	"""Counts for the current round, shown on the policy form."""
	frappe.has_permission("HR Policy", "read", doc=name, throw=True)
	policy = frappe.get_doc("HR Policy", name)
	if not policy.current_round:
		return {}
	rows = frappe.get_all(
		"Document Acknowledgement",
		filters={"document_type": "HR Policy", "document_name": name, "round": policy.current_round},
		fields=["status", "count(name) as count"],
		group_by="status",
	)
	counts = {r.status: r.count for r in rows}
	required = sum(v for k, v in counts.items() if k != "Superseded")
	return {
		"round": policy.current_round,
		"required": required,
		"acknowledged": counts.get("Acknowledged", 0),
		"pending": counts.get("Pending", 0),
		"overdue": counts.get("Overdue", 0),
	}
