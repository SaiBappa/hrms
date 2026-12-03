# Copyright (c) 2026, Ahmed Shafeez and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class ContractTemplate(Document):
	def validate(self):
		self.validate_clauses()
		self.bump_version()

	def validate_clauses(self):
		seen = set()
		for row in self.clauses:
			if row.clause in seen:
				frappe.throw(
					_("Row {0}: clause {1} is listed twice.").format(row.idx, frappe.bold(row.clause))
				)
			seen.add(row.clause)

			clause = frappe.db.get_value(
				"Contract Clause", row.clause, ["residency", "status", "jurisdiction"], as_dict=True
			)
			if clause.residency not in ("Both", self.residency):
				frappe.throw(
					_(
						"Row {0}: clause {1} is for {2} employees, but this template is for {3} employees."
					).format(row.idx, frappe.bold(row.clause), clause.residency, self.residency)
				)
			if clause.jurisdiction and clause.jurisdiction != self.jurisdiction:
				frappe.throw(
					_("Row {0}: clause {1} belongs to jurisdiction {2}.").format(
						row.idx, frappe.bold(row.clause), clause.jurisdiction
					)
				)
			if self.status == "Published" and clause.status != "Published":
				frappe.throw(
					_("Row {0}: clause {1} is {2}. Publish it before publishing this template.").format(
						row.idx, frappe.bold(row.clause), clause.status
					)
				)

	def bump_version(self):
		if self.is_new():
			return
		before = self.get_doc_before_save()
		if not before:
			return
		watched = ("document_title", "preamble", "closing")
		changed = any(before.get(f) != self.get(f) for f in watched) or [
			r.clause for r in before.clauses
		] != [r.clause for r in self.clauses]
		if changed:
			self.version = (self.version or 1) + 1
