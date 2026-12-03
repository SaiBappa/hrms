"""Per-site switch for the HR Documents module, which is sold as a separate subscription.

The switch is the `enable_hr_documents` key in site_config.json (or common_site_config.json for a
whole bench). It lives there rather than in a settings doctype so that only whoever runs the bench,
not a System Manager on the site, can turn the module on:

	bench --site <site> set-config -p enable_hr_documents 1
	bench --site <site> execute hrms.hr_documents.subscription.apply

`apply` also runs on every migrate and once a day, so the second command only makes the change
show up sooner.

When the module is off:
	- every HR Documents doctype denies access (form, list, reports, API),
	- its API endpoints and the /my-documents portal page are refused,
	- its daily job and Employee hook do nothing, and nothing is seeded on migrate,
	- its sidebar, dock entry and workspace are hidden by blocking the module for every user,
	- the My Documents portal menu item is disabled.
The doctypes and their data stay in place, so turning the module back on loses nothing.
"""

import frappe
from frappe import _

FLAG = "enable_hr_documents"
MODULE = "HR Documents"
PORTAL_ROUTE = "/my-documents"
API_PREFIX = "hrms.hr_documents."

# Every non-child doctype in the module. Child tables are only reached through their parents.
DOCTYPES = (
	"AI Draft Request",
	"Contract Clause",
	"Contract Template",
	"Document Acknowledgement",
	"Employee Contract",
	"HR Document Settings",
	"HR Policy",
	"Job Description",
	"Jurisdiction",
)


def is_enabled() -> bool:
	flag = frappe.conf.get(FLAG)
	if flag is not None:
		return bool(flag)

	# Not set yet: a site still listing the old standalone app had the module before the move.
	# This covers the window between deploying this code and the migrate that writes the flag
	# (hrms.patches.v17_0.move_hr_documents_into_hrms), so production never sees it switch off.
	return "hr_documents" in (frappe.get_installed_apps() or [])


def ensure_enabled() -> None:
	if not is_enabled():
		frappe.throw(
			_("HR Documents is not part of this site's subscription."),
			frappe.PermissionError,
			title=_("Not Subscribed"),
		)


# ---------------------------------------------------------------------- permission hooks


def has_permission(doc, ptype=None, user=None, debug=False) -> bool:
	# Controller hooks can only deny, so True defers to the normal role permissions.
	return is_enabled()


def get_permission_query_conditions(user=None, doctype=None) -> str:
	return "" if is_enabled() else "1=0"


def before_request() -> None:
	"""Refuse this module's whitelisted methods when the module is off."""
	if is_enabled():
		return

	request = getattr(frappe.local, "request", None)
	path = request.path if request else ""
	cmd = (frappe.local.form_dict or {}).get("cmd") or ""
	if path.startswith("/api/method/" + API_PREFIX) or path.startswith("/api/v2/method/" + API_PREFIX):
		ensure_enabled()
	if cmd.startswith(API_PREFIX):
		ensure_enabled()


# ---------------------------------------------------------------------- navigation


def apply() -> None:
	"""Bring navigation in line with the flag. Safe to run any number of times."""
	enabled = is_enabled()
	changed = _sync_module_block(enabled)
	changed = _sync_portal_menu(enabled) or changed
	if changed:
		frappe.clear_cache()


def _sync_module_block(enabled: bool) -> bool:
	blocked = set(
		frappe.get_all("Block Module", filters={"module": MODULE, "parenttype": "User"}, pluck="parent")
	)

	if enabled:
		if blocked:
			frappe.db.delete("Block Module", {"module": MODULE, "parenttype": "User"})
		return bool(blocked)

	missing = [
		user
		for user in frappe.get_all("User", filters={"user_type": "System User"}, pluck="name")
		if user not in blocked
	]
	for user in missing:
		_add_block_row(user)
	return bool(missing)


def _add_block_row(user: str) -> None:
	# Written directly so a migrate or scheduler run never trips over a user record that fails
	# validation for unrelated reasons.
	frappe.get_doc(
		{
			"doctype": "Block Module",
			"parent": user,
			"parenttype": "User",
			"parentfield": "block_modules",
			"module": MODULE,
			"idx": (frappe.db.count("Block Module", {"parent": user, "parenttype": "User"}) or 0) + 1,
		}
	).db_insert()


def block_module_for_new_user(doc, method=None) -> None:
	"""User.before_insert: a user created while the module is off starts with it hidden."""
	if is_enabled() or doc.user_type not in (None, "", "System User"):
		return
	if not any(row.module == MODULE for row in doc.get("block_modules") or []):
		doc.append("block_modules", {"module": MODULE})


def _sync_portal_menu(enabled: bool) -> bool:
	filters = {"route": PORTAL_ROUTE, "parenttype": "Portal Settings", "enabled": 0 if enabled else 1}
	if not frappe.db.exists("Portal Menu Item", filters):
		return False
	frappe.db.set_value("Portal Menu Item", filters, "enabled", 1 if enabled else 0)
	return True


# ---------------------------------------------------------------------- guarded entry points


def daily() -> None:
	apply()
	if not is_enabled():
		return

	from hrms.hr_documents import tasks

	tasks.daily()


def on_employee_update(doc, method=None) -> None:
	if not is_enabled():
		return

	from hrms.hr_documents.policies.acknowledgement import on_employee_change

	on_employee_change(doc, method)


def after_migrate() -> None:
	if is_enabled():
		from hrms.hr_documents.setup.install import setup

		setup()
	apply()
