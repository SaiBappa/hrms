# Copyright (c) 2026, Ahmed Shafeez and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class HRDocumentSettings(Document):
	def validate(self):
		for field in ("expiry_reminder_days", "passport_reminder_days"):
			value = (self.get(field) or "").replace(" ", "")
			parts = [p for p in value.split(",") if p]
			if any(not p.isdigit() for p in parts):
				frappe.throw(
					_("{0} must be whole numbers separated by commas, e.g. 90,60,30,7.").format(
						self.meta.get_label(field)
					)
				)
			self.set(field, ",".join(sorted(set(parts), key=int, reverse=True)))

		seen = set()
		for row in self.category_map:
			if row.employment_type in seen:
				frappe.throw(
					_("Employment Type {0} is mapped twice.").format(frappe.bold(row.employment_type))
				)
			seen.add(row.employment_type)

	def after_insert(self):
		from hrms.hr_documents.setup.install import install_policy_pack

		install_policy_pack([self.company])
