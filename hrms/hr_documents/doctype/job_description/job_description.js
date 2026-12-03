// Copyright (c) 2026, Ahmed Shafeez and contributors
// For license information, please see license.txt

frappe.ui.form.on("Job Description", {
	refresh(frm) {
		if (frm.is_new()) return;
		const method = "hrms.hr_documents.doctype.job_description.job_description";

		if (frm.doc.status === "Approved" || frm.doc.status === "Superseded") {
			frm.dashboard.set_headline(
				frm.doc.status === "Approved"
					? __("Approved job descriptions are read-only. Use New Version to change it.")
					: __("Superseded by a newer version."),
				"blue",
			);
			frm.add_custom_button(__("New Version"), () =>
				frappe.call({ method: `${method}.make_new_version`, args: { source_name: frm.doc.name } }).then(({ message }) =>
					frappe.set_route("Form", "Job Description", message),
				),
			);
		}

		if (frm.doc.current_round) {
			frappe.call({ method: `${method}.get_compliance`, args: { name: frm.doc.name } }).then(({ message: c }) => {
				if (!c || !c.required) return;
				const pct = Math.round((100 * c.acknowledged) / c.required);
				frm.dashboard.add_indicator(
					__("{0} of {1} employees acknowledged ({2}%)", [c.acknowledged, c.required, pct]),
					pct === 100 ? "green" : c.overdue ? "red" : "orange",
				);
			});
			frm.add_custom_button(__("Acknowledgements"), () =>
				frappe.set_route("List", "Document Acknowledgement", {
					document_type: "Job Description",
					document_name: frm.doc.name,
				}),
			);
		}
	},
});
