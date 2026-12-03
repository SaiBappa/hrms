// Copyright (c) 2026, Ahmed Shafeez and contributors
// For license information, please see license.txt

const CONTRACT_METHOD = "hrms.hr_documents.doctype.employee_contract.employee_contract";

frappe.ui.form.on("Employee Contract", {
	setup(frm) {
		frm.set_query("contract_template", () => ({
			filters: {
				status: "Published",
				residency: frm.doc.residency,
				contract_category: frm.doc.contract_category,
				jurisdiction: frm.doc.jurisdiction,
			},
		}));
		frm.set_query("previous_contract", () => ({
			filters: { employee: frm.doc.employee, docstatus: 1 },
		}));
	},

	refresh(frm) {
		if (!frm.is_new()) {
			frm.add_custom_button(__("Preview"), () => show_preview(frm));
		}

		if (frm.doc.docstatus === 1) {
			frm.add_custom_button(__("Regenerate PDF and Word"), () =>
				frappe.call({
					method: "hrms.hr_documents.contracts.files.regenerate_files",
					args: { name: frm.doc.name },
					freeze: true,
					callback: () => frm.reload_doc(),
				}),
			);
		}

		if (["Active", "Signed"].includes(frm.doc.status)) {
			if (frm.doc.contract_category !== "Permanent") {
				frm.add_custom_button(__("Renewal"), () => follow_up(frm, "make_renewal"), __("Create"));
			}
			frm.add_custom_button(__("Amendment"), () => follow_up(frm, "make_amendment"), __("Create"));
		}

		if (frm.doc.requires_director_approval && frm.doc.docstatus === 0) {
			frm.dashboard.set_headline(
				__("This contract needs Director approval (foreign employee or pay above the company threshold)."),
				"orange",
			);
		}

		if (["Approved", "Sent for Signature"].includes(frm.doc.status) && !frm.doc.signed_file) {
			frm.dashboard.set_headline(
				__("Attach the signed copy and click Update, then use Actions → Mark Signed."),
				"blue",
			);
		}
	},

	contract_category(frm) {
		if (frm.doc.contract_category === "Permanent") frm.set_value("end_date", null);
		pick_template(frm);
	},

	residency(frm) {
		pick_template(frm);
	},
});

function pick_template(frm) {
	if (!frm.doc.residency || !frm.doc.contract_category || !frm.doc.jurisdiction) return;
	frappe.db
		.get_value(
			"Contract Template",
			{
				status: "Published",
				residency: frm.doc.residency,
				contract_category: frm.doc.contract_category,
				jurisdiction: frm.doc.jurisdiction,
			},
			"name",
		)
		.then((r) => frm.set_value("contract_template", (r.message && r.message.name) || null));
}

function show_preview(frm) {
	frappe.call({
		method: `${CONTRACT_METHOD}.get_preview`,
		args: { name: frm.doc.name },
		freeze: true,
		callback: (r) => {
			const dialog = new frappe.ui.Dialog({
				title: __("Contract Preview"),
				size: "extra-large",
				fields: [{ fieldtype: "HTML", fieldname: "preview" }],
				primary_action_label: __("Print"),
				primary_action: () => frm.print_doc(),
			});
			dialog.fields_dict.preview.$wrapper.html(
				`<div class="hrd-preview" style="max-height:70vh;overflow:auto;padding:8px 16px;">${r.message || ""}</div>`,
			);
			dialog.show();
		},
	});
}

function follow_up(frm, method) {
	frappe.call({
		method: `${CONTRACT_METHOD}.${method}`,
		args: { source_name: frm.doc.name },
		freeze: true,
		callback: (r) => r.message && frappe.set_route("Form", "Employee Contract", r.message),
	});
}
