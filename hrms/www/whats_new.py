import frappe
from frappe import _

from hrms.hr.doctype.product_update.product_update import get_whats_new_context

no_cache = 1


def get_context(context):
	if frappe.session.user == "Guest":
		frappe.local.flags.redirect_location = "/login?redirect-to=/whats-new"
		raise frappe.Redirect

	context.no_cache = 1
	context.show_sidebar = False
	context.title = _("What's New")
	context.can_manage = frappe.has_permission("Product Update", "write")
	context.update(get_whats_new_context())
	return context
