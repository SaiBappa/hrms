"""Take over the HR Documents module from the standalone `hr_documents` app.

The module, its doctypes and its data stay exactly as they are. Only ownership moves:
	- `Module Def` "HR Documents" is re-pointed from `hr_documents` to `hrms`,
	- `hr_documents` is dropped from the site's installed apps WITHOUT uninstalling it
	  (an uninstall deletes the module's doctypes and every record in them),
	- its old scheduled job is removed (hrms registers its own),
	- a site that was using the app gets `enable_hr_documents` in its site_config, so it keeps the
	  module after the move. Sites that never had the app keep it switched off.

Runs before model sync, so the doctype sync that follows already treats the module as hrms's.
"""

import frappe
from frappe.installer import remove_from_installed_apps, update_site_config

from hrms.hr_documents.subscription import FLAG, MODULE

OLD_APP = "hr_documents"


def execute():
	if OLD_APP in frappe.get_all_apps(with_internal_apps=False):
		# Both apps would claim the same doctypes, hooks and scheduler jobs. Stop before anything
		# changes; nothing has been written yet, so the site keeps running the old app.
		raise Exception(
			f"The {OLD_APP} app is still on this bench, but hrms now ships the {MODULE} module. "
			f"Remove {OLD_APP} from sites/apps.txt (do not run uninstall-app) and run migrate again."
		)

	module_app = frappe.db.get_value("Module Def", MODULE, "app_name")
	was_installed = OLD_APP in (frappe.get_installed_apps() or []) or module_app == OLD_APP

	if module_app and module_app != "hrms":
		frappe.db.set_value("Module Def", MODULE, "app_name", "hrms", update_modified=False)

	if OLD_APP in (frappe.get_installed_apps() or []):
		remove_from_installed_apps(OLD_APP)

	frappe.db.delete("Scheduled Job Type", {"method": ("like", f"{OLD_APP}.%")})

	if was_installed and not frappe.conf.get(FLAG):
		update_site_config(FLAG, 1)
		frappe.local.conf[FLAG] = 1

	frappe.clear_cache()
