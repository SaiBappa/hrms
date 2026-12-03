// Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
// For license information, please see license.txt

frappe.ui.form.on("Asset Acceptance", {
	refresh(frm) {
		if (frm.doc.status === "Accepted") {
			frm.set_intro(
				__("Accepted by {0} on {1}", [
					frm.doc.employee_name || frm.doc.employee,
					frappe.datetime.str_to_user(frm.doc.accepted_on),
				]),
				"green",
			);
		} else if (frm.doc.status === "Pending") {
			frm.set_intro(__("Waiting for the employee to accept this asset."), "orange");
		}
	},
});
