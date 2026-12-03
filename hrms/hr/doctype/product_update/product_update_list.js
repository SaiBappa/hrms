// Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
// For license information, please see license.txt

frappe.listview_settings["Product Update"] = {
	add_fields: ["status", "published"],
	get_indicator(doc) {
		if (!doc.published) return [__("Draft"), "gray", "published,=,0"];
		if (doc.status === "Released") return [__("Released"), "green", "status,=,Released"];
		if (doc.status === "In Progress") return [__("In Progress"), "orange", "status,=,In Progress"];
		return [__("Planned"), "blue", "status,=,Planned"];
	},
	onload(listview) {
		listview.page.add_inner_button(__("View What's New Page"), () => {
			window.open("/whats-new", "_blank");
		});
	},
};
