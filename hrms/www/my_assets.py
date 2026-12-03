import frappe
from frappe import _

no_cache = 1


def get_context(context):
	if frappe.session.user == "Guest":
		frappe.local.flags.redirect_location = "/login?redirect-to=/my-assets"
		raise frappe.Redirect

	context.no_cache = 1
	context.show_sidebar = False
	context.title = _("My Assets")
	context.employee = frappe.db.get_value(
		"Employee",
		{"user_id": frappe.session.user, "status": ("!=", "Left")},
		["name", "employee_name", "company"],
		as_dict=True,
	)
	return context
