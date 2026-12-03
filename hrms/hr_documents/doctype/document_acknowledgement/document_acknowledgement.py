# Copyright (c) 2026, Ahmed Shafeez and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class DocumentAcknowledgement(Document):
	def validate(self):
		if self.is_new() and frappe.db.exists(
			"Document Acknowledgement",
			{
				"employee": self.employee,
				"document_type": self.document_type,
				"document_name": self.document_name,
				"round": self.round,
			},
		):
			frappe.throw(_("This employee already has an acknowledgement for this round."))
