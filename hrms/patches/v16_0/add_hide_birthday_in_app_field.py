from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields


def execute():
	create_custom_fields(
		{
			"Employee": [
				{
					"fieldname": "hide_birthday_in_app",
					"fieldtype": "Check",
					"label": _("Hide Birthday from Colleagues"),
					"description": _("Don't show this employee's birthday on the employee app's Home screen"),
					"insert_after": "date_of_birth",
				}
			]
		},
		ignore_validate=True,
	)
