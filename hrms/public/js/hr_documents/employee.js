frappe.ui.form.on("Employee", {
	refresh(frm) {
		if (frm.is_new() || !frappe.model.can_create("Employee Contract")) return;

		frm.add_custom_button(
			__("Contract"),
			() => {
				frappe.call({
					method: "hrms.hr_documents.contracts.generator.make_contract",
					args: { employee: frm.doc.name },
					freeze: true,
					freeze_message: __("Preparing contract..."),
					callback: (r) => r.message && frappe.set_route("Form", "Employee Contract", r.message),
				});
			},
			__("Create"),
		);

		frm.add_custom_button(
			__("Contracts"),
			() => frappe.set_route("List", "Employee Contract", { employee: frm.doc.name }),
			__("View"),
		);
	},
});
