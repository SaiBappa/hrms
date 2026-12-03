# Copyright (c) 2026, Ahmed Shafeez and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import flt


def execute(filters=None):
	filters = frappe._dict(filters or {})
	by_department = filters.get("group_by") == "Department"
	rows = get_rows(filters, by_department)
	return get_columns(by_department), rows, None, get_chart(rows, by_department), get_summary(rows)


def get_columns(by_department: bool) -> list[dict]:
	columns = [
		{
			"label": _("Policy"),
			"fieldname": "policy",
			"fieldtype": "Link",
			"options": "HR Policy",
			"width": 130,
		},
		{"label": _("Title"), "fieldname": "title", "fieldtype": "Data", "width": 260},
		{"label": _("Round"), "fieldname": "round", "fieldtype": "Data", "width": 80},
	]
	if by_department:
		columns.append(
			{
				"label": _("Department"),
				"fieldname": "department",
				"fieldtype": "Link",
				"options": "Department",
				"width": 170,
			}
		)
	columns += [
		{"label": _("Required"), "fieldname": "required", "fieldtype": "Int", "width": 90},
		{"label": _("Acknowledged"), "fieldname": "acknowledged", "fieldtype": "Int", "width": 115},
		{"label": _("Pending"), "fieldname": "pending", "fieldtype": "Int", "width": 90},
		{"label": _("Overdue"), "fieldname": "overdue", "fieldtype": "Int", "width": 90},
		{"label": _("Completion %"), "fieldname": "completion", "fieldtype": "Percent", "width": 115},
	]
	return columns


def get_rows(filters, by_department: bool) -> list[dict]:
	policy_filters = {"status": "Published", "requires_ack": 1}
	if filters.company:
		policy_filters["company"] = filters.company
	if filters.policy:
		policy_filters["name"] = filters.policy
	if filters.category:
		policy_filters["category"] = filters.category
	policies = frappe.get_all(
		"HR Policy", filters=policy_filters, fields=["name", "title", "current_round"], order_by="title asc"
	)
	if not policies:
		return []

	ack = frappe.qb.DocType("Document Acknowledgement")
	query = (
		frappe.qb.from_(ack)
		.select(
			ack.document_name,
			ack.round,
			ack.department,
			ack.status,
			frappe.query_builder.functions.Count("*").as_("n"),
		)
		.where(ack.document_type == "HR Policy")
		.where(ack.document_name.isin([p.name for p in policies]))
		.where(ack.status != "Superseded")
		.groupby(ack.document_name, ack.round, ack.department, ack.status)
	)
	if filters.department:
		query = query.where(ack.department == filters.department)
	counts = query.run(as_dict=True)

	rows: dict[tuple, dict] = {}
	for p in policies:
		for c in counts:
			if c.document_name != p.name or c.round != p.current_round:
				continue
			key = (p.name, c.department if by_department else None)
			row = rows.setdefault(
				key,
				{
					"policy": p.name,
					"title": p.title,
					"round": p.current_round,
					"department": c.department if by_department else None,
					"required": 0,
					"acknowledged": 0,
					"pending": 0,
					"overdue": 0,
				},
			)
			row["required"] += c.n
			if c.status in ("Acknowledged", "Pending", "Overdue"):
				row[c.status.lower()] += c.n

	result = list(rows.values())
	for r in result:
		r["completion"] = flt(100 * r["acknowledged"] / r["required"], 1) if r["required"] else 0
	result.sort(key=lambda r: (r["completion"], r["title"], r["department"] or ""))
	return result


def get_chart(rows: list[dict], by_department: bool) -> dict | None:
	if not rows or by_department:
		return None
	rows = sorted(rows, key=lambda r: r["completion"])[:20]
	return {
		"data": {
			"labels": [r["policy"] for r in rows],
			"datasets": [{"name": _("Completion %"), "values": [r["completion"] for r in rows]}],
		},
		"type": "bar",
		"colors": ["#2E7D6B"],
		"barOptions": {"spaceRatio": 0.4},
		"axisOptions": {"xIsSeries": 0},
	}


def get_summary(rows: list[dict]) -> list[dict]:
	required = sum(r["required"] for r in rows)
	acknowledged = sum(r["acknowledged"] for r in rows)
	overdue = sum(r["overdue"] for r in rows)
	pct = flt(100 * acknowledged / required, 1) if required else 0
	return [
		{
			"label": _("Overall Completion"),
			"value": f"{pct}%",
			"indicator": "green" if pct == 100 else "orange",
			"datatype": "Data",
		},
		{"label": _("Acknowledged"), "value": acknowledged, "indicator": "green", "datatype": "Int"},
		{
			"label": _("Overdue"),
			"value": overdue,
			"indicator": "red" if overdue else "green",
			"datatype": "Int",
		},
	]
