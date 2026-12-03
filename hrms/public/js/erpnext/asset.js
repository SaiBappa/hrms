frappe.ui.form.on("Asset", {
	refresh(frm) {
		if (frm.is_new() || !frm.doc.custodian) return;

		frappe
			.call({
				method: "hrms.hr.doctype.asset_acceptance.asset_acceptance.get_asset_acceptance",
				args: { asset: frm.doc.name },
			})
			.then(({ message: acc }) => {
				if (!acc) return;
				const who = acc.employee_name || acc.employee;
				const link = frappe.utils.get_form_link("Asset Acceptance", acc.name, true, __("View"));
				if (acc.status === "Accepted") {
					frm.dashboard.set_headline_alert(
						__("Accepted by {0} on {1}", [
							frappe.utils.escape_html(who),
							frappe.datetime.str_to_user(acc.accepted_on),
						]) + ` · ${link}`,
						"green",
					);
				} else {
					frm.dashboard.set_headline_alert(
						__("Issued to {0} on {1}, awaiting their acceptance", [
							frappe.utils.escape_html(who),
							frappe.datetime.str_to_user(acc.issued_on),
						]) + ` · ${link}`,
						"orange",
					);
				}
			});
	},
});
