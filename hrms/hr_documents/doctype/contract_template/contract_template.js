// Copyright (c) 2026, Ahmed Shafeez and contributors
// For license information, please see license.txt

frappe.ui.form.on("Contract Template", {
	refresh(frm) {
		if (frm.doc.status === "Draft") {
			frm.dashboard.set_headline(
				__(
					"Draft templates cannot be used. Have this template reviewed by a qualified employment lawyer, then set Status to Published.",
				),
				"orange",
			);
		}
	},
});
