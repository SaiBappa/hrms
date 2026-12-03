// Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
// For license information, please see license.txt

frappe.ui.form.on("Product Update", {
	refresh(frm) {
		frm.add_custom_button(__("View What's New Page"), () => {
			window.open("/whats-new", "_blank");
		});
	},
});
