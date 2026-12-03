// "Draft with AI" for Job Description, HR Policy and Contract Clause.
// Loaded through doctype_js for each of them; registers once per page load.
(() => {
	const EDITABLE = {
		"Job Description": ["Draft"],
		"HR Policy": ["Draft", "Under Review"],
		"Contract Clause": ["Draft"],
	};
	window.hrd_ai_registered = window.hrd_ai_registered || new Set();

	function refresh(frm) {
		if (frm.is_new()) return;
		const editable = EDITABLE[frm.doctype].includes(frm.doc.status);

		if (frm.doc.ai_generated && editable) {
			const legal = frm.doctype !== "Job Description";
			frm.dashboard.set_headline(
				legal
					? __(
							"AI draft, not yet reviewed. Check every statement and the sources before sending it on. Have it reviewed by a qualified Maldivian employment lawyer before use.",
						)
					: __("AI draft, not yet reviewed. Check every section before sending it for review."),
				"orange",
			);
		}
		if (!editable || !frm.has_perm("write")) return;

		frm.add_custom_button(
			frm.doc.ai_generated ? __("Redraft with AI") : __("Draft with AI"),
			() => open_dialog(frm),
		);
	}

	function open_dialog(frm) {
		const fields = [
			{
				fieldtype: "HTML",
				options: `<p class="text-muted small">${__(
					"The draft replaces the current text of this {0}. Only the role, company, industry and your notes are sent. Never include employee names, IDs or salaries.",
					[__(frm.doctype)],
				)}</p>`,
			},
		];
		if (frm.doctype === "Job Description") {
			fields.push({
				fieldname: "grades",
				fieldtype: "MultiSelectList",
				label: __("Levels (Employee Grades)"),
				description: __("Adds a level section for each grade, e.g. Junior, Senior."),
				default: (frm.doc.levels || []).map((r) => r.employee_grade),
				get_data: (txt) => frappe.db.get_link_options("Employee Grade", txt),
			});
		}
		fields.push({
			fieldname: "notes",
			fieldtype: "Small Text",
			label: __("Notes for the AI"),
			description:
				frm.doctype === "Job Description"
					? __("3 to 5 lines: what is special about the role here, systems used, shift pattern, team size.")
					: __("What to change or emphasise, and anything specific to how your company works."),
		});

		const d = new frappe.ui.Dialog({
			title: __("Draft with AI"),
			fields,
			primary_action_label: __("Write Draft"),
			primary_action(values) {
				const run = () =>
					frappe
						.call({
							method: "hrms.hr_documents.ai.drafting.request_draft",
							args: {
								doctype: frm.doctype,
								name: frm.doc.name,
								notes: values.notes || "",
								grades: values.grades || [],
							},
							json: true,
							freeze: true,
						})
						.then(() => {
							d.hide();
							frappe.show_alert({
								message: __("Writing the draft. This page updates when it is ready, usually within a few minutes."),
								indicator: "blue",
							});
						});
				if (frm.is_dirty()) frm.save().then(run);
				else run();
			},
		});
		d.show();
	}

	for (const doctype of Object.keys(EDITABLE)) {
		if (window.hrd_ai_registered.has(doctype)) continue;
		window.hrd_ai_registered.add(doctype);
		frappe.ui.form.on(doctype, { refresh });
	}

	if (!window.hrd_ai_realtime) {
		window.hrd_ai_realtime = true;
		frappe.realtime.on("hr_documents_ai_draft", (data) => {
			if (data.status === "Failed") {
				frappe.msgprint({ title: __("AI Draft Failed"), message: data.error, indicator: "red" });
			} else {
				frappe.show_alert({ message: __("AI draft ready for {0}", [data.name]), indicator: "green" });
			}
			if (cur_frm && cur_frm.doctype === data.doctype && cur_frm.doc.name === data.name) cur_frm.reload_doc();
		});
	}
})();
