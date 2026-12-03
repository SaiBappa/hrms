// Copyright (c) 2026, Ahmed Shafeez and contributors
// For license information, please see license.txt

const GENERATOR = "hrms.hr_documents.contracts.generator";

frappe.listview_settings["Employee Contract"] = {
	add_fields: ["status", "contract_category", "residency"],
	has_indicator_for_draft: true,

	get_indicator(doc) {
		const colours = {
			Draft: "red",
			"HR Review": "orange",
			"Department Head Review": "orange",
			"Director Review": "orange",
			Approved: "blue",
			"Sent for Signature": "purple",
			Signed: "cyan",
			Active: "green",
			Expired: "gray",
			Superseded: "gray",
			Terminated: "darkgrey",
			Cancelled: "red",
		};
		return [__(doc.status), colours[doc.status] || "gray", `status,=,${doc.status}`];
	},

	onload(listview) {
		if (!frappe.model.can_create("Employee Contract")) return;
		listview.page.add_inner_button(__("Generate Missing Contracts"), () => open_generator());

		frappe.realtime.off("hr_documents_contracts_created");
		frappe.realtime.on("hr_documents_contracts_created", (result) => {
			show_result(result);
			listview.refresh();
		});
	},
};

function open_generator() {
	const dialog = new frappe.ui.Dialog({
		title: __("Generate Missing Contracts"),
		size: "large",
		fields: [
			{
				fieldtype: "Link",
				fieldname: "company",
				label: __("Company"),
				options: "Company",
				default: frappe.defaults.get_user_default("Company"),
				onchange: () => load(),
			},
			{ fieldtype: "Column Break" },
			{
				fieldtype: "Link",
				fieldname: "department",
				label: __("Department"),
				options: "Department",
				onchange: () => load(),
			},
			{ fieldtype: "Section Break" },
			{ fieldtype: "HTML", fieldname: "summary" },
			{ fieldtype: "MultiCheck", fieldname: "employees", label: __("Employees"), columns: 2, options: [] },
		],
		primary_action_label: __("Create Draft Contracts"),
		primary_action(values) {
			const employees = values.employees || [];
			if (!employees.length) {
				frappe.msgprint(__("Select at least one employee."));
				return;
			}
			frappe.call({
				method: `${GENERATOR}.create_contracts`,
				args: { employees },
				json: true,
				freeze: true,
				freeze_message: __("Creating {0} draft contracts...", [employees.length]),
				callback: (r) => {
					dialog.hide();
					if (r.message.queued) {
						frappe.show_alert({
							message: __("Creating {0} contracts in the background. You will be notified when done.", [
								r.message.count,
							]),
							indicator: "blue",
						});
					} else {
						show_result(r.message);
						cur_list && cur_list.refresh();
					}
				},
			});
		},
	});

	function load() {
		const { company, department } = dialog.get_values(true);
		frappe.call({
			method: `${GENERATOR}.get_employees_without_contract`,
			args: { company, department },
			callback: (r) => {
				const rows = r.message || [];
				const field = dialog.fields_dict.employees;
				field.df.options = rows.map((e) => ({
					label: `${e.employee_name} · ${e.designation || __("No designation")}${
						e.nationality ? " · " + e.nationality : ""
					}`,
					value: e.name,
					checked: 1,
				}));
				field.refresh();
				dialog.fields_dict.summary.$wrapper.html(
					rows.length
						? `<p class="text-muted">${__(
								"{0} active employees have no open contract. Untick anyone you want to skip.",
								[rows.length],
						  )}</p>`
						: `<p class="text-muted">${__("Every active employee already has an open contract.")}</p>`,
				);
			},
		});
	}

	dialog.show();
	load();
}

function show_result(result) {
	const created = result.created || [];
	const failed = result.failed || [];
	let html = `<p>${__("{0} draft contracts created.", [created.length])}</p>`;
	if (failed.length) {
		html += `<p>${__("{0} could not be created:", [failed.length])}</p><ul>`;
		failed.forEach((f) => {
			html += `<li><b>${frappe.utils.escape_html(f.employee)}</b>: ${frappe.utils.escape_html(f.error)}</li>`;
		});
		html += "</ul>";
	}
	frappe.msgprint({ title: __("Contract Generation"), message: html, indicator: failed.length ? "orange" : "green" });
}
