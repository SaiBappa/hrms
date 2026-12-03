# Copyright (c) 2026, Ahmed Shafeez and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cstr


class ContractClause(Document):
	def validate(self):
		self.validate_condition()
		self.validate_jinja()
		self.bump_version()

	def validate_condition(self):
		condition = cstr(self.condition).strip()
		if not condition:
			return
		try:
			compile(condition, "<condition>", "eval")
		except SyntaxError as e:
			frappe.throw(_("The condition is not a valid expression: {0}").format(e.msg))

	def validate_jinja(self):
		from frappe.utils.jinja import validate_template

		validate_template(cstr(self.body))

	def bump_version(self):
		if self.is_new():
			return
		before = self.get_doc_before_save()
		if before and (before.body != self.body or before.condition != self.condition):
			self.version = (self.version or 1) + 1
