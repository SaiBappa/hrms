// Copyright (c) 2026, Ahmed Shafeez and contributors
// For license information, please see license.txt

frappe.query_reports["Policy Acknowledgement Compliance"] = {
	filters: [
		{
			fieldname: "company",
			label: __("Company"),
			fieldtype: "Link",
			options: "Company",
			default: frappe.defaults.get_user_default("Company"),
			reqd: 1,
		},
		{ fieldname: "category", label: __("Category"), fieldtype: "Select", options: "\nInformation Security\nHR and Conduct\nOther" },
		{
			fieldname: "policy",
			label: __("Policy"),
			fieldtype: "Link",
			options: "HR Policy",
			get_query: () => ({ filters: { company: frappe.query_report.get_filter_value("company"), status: "Published" } }),
		},
		{ fieldname: "department", label: __("Department"), fieldtype: "Link", options: "Department" },
		{ fieldname: "group_by", label: __("Group By"), fieldtype: "Select", options: "Policy\nDepartment", default: "Policy" },
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (column.fieldname === "completion" && data) {
			const colour = data.completion >= 100 ? "green" : data.overdue ? "red" : "orange";
			value = `<span class="indicator-pill ${colour}">${value}</span>`;
		}
		return value;
	},
};
