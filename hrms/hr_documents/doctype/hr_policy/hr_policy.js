// Copyright (c) 2026, Ahmed Shafeez and contributors
// For license information, please see license.txt

frappe.ui.form.on("HR Policy", {
	refresh(frm) {
		if (frm.is_new()) return;

		if (frm.doc.status === "Draft" && frm.doc.version === 0) {
			frm.dashboard.set_headline(
				__(
					"Starter policy. Adapt it to how your company actually works, set who it applies to, then submit it for review.",
				),
				"orange",
			);
		}
		if (frm.doc.status === "Published") {
			frm.dashboard.set_headline(
				__("Published policies are read-only. Use Actions → Start Review to change the text."),
				"blue",
			);
		}

		if (frm.doc.current_round) {
			frappe.call({
				method: "hrms.hr_documents.doctype.hr_policy.hr_policy.get_compliance",
				args: { name: frm.doc.name },
				callback: ({ message: c }) => {
					if (!c || !c.required) return;
					const pct = Math.round((100 * c.acknowledged) / c.required);
					frm.dashboard.add_indicator(
						__("Round {0}: {1} of {2} acknowledged ({3}%)", [c.round, c.acknowledged, c.required, pct]),
						pct === 100 ? "green" : c.overdue ? "red" : "orange",
					);
				},
			});
			frm.add_custom_button(__("Acknowledgements"), () =>
				frappe.set_route("List", "Document Acknowledgement", {
					document_type: "HR Policy",
					document_name: frm.doc.name,
					round: frm.doc.current_round,
				}),
			);
		}
	},
});
