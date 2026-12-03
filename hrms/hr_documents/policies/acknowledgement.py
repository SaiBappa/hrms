"""Who must acknowledge which policy, and keeping Document Acknowledgement rows in step.

A published policy has one *current round* (e.g. "v3" after the third publication, or "2027" for the
annual round). An employee is compliant when they have an Acknowledged row for the policy's current
round. `sync_policy` is idempotent: it creates missing Pending rows for everyone the policy applies to
and supersedes open rows from older rounds, so it handles new hires, moves between departments,
new versions and annual rounds the same way.
"""

import frappe
from frappe import _
from frappe.utils import add_days, cint, getdate, now_datetime, today

POLICY = "HR Policy"
OPEN = ("Pending", "Overdue")
MONTHS = (
	"January",
	"February",
	"March",
	"April",
	"May",
	"June",
	"July",
	"August",
	"September",
	"October",
	"November",
	"December",
)


def get_settings(company: str) -> frappe._dict:
	return (
		frappe.db.get_value(
			"HR Document Settings",
			company,
			["ack_due_days", "annual_ack_month", "ack_escalation_days", "policy_review_reminder_days"],
			as_dict=True,
		)
		or frappe._dict()
	)


# ---------------------------------------------------------------------- applicability


def _active_employees(company: str, **filters) -> list[frappe._dict]:
	return frappe.get_all(
		"Employee",
		filters={"company": company, "status": "Active", **filters},
		fields=["name", "user_id", "date_of_joining", "department", "designation"],
	)


def get_applicable_employees(policy) -> list[frappe._dict]:
	"""Active employees of the policy's company that the policy's Applies To rows cover."""
	rows = policy.applies_to or []
	if not rows or any(r.applies_to == "All" for r in rows):
		return _active_employees(policy.company)

	found: dict[str, frappe._dict] = {}
	departments = [r.department for r in rows if r.applies_to == "Department" and r.department]
	designations = [r.designation for r in rows if r.applies_to == "Designation" and r.designation]
	roles = [r.role for r in rows if r.applies_to == "Role" and r.role]

	if departments:
		for e in _active_employees(policy.company, department=("in", departments)):
			found[e.name] = e
	if designations:
		for e in _active_employees(policy.company, designation=("in", designations)):
			found[e.name] = e
	if roles:
		users = frappe.get_all(
			"Has Role", filters={"role": ("in", roles), "parenttype": "User"}, pluck="parent", distinct=True
		)
		if users:
			for e in _active_employees(policy.company, user_id=("in", users)):
				found[e.name] = e
	return list(found.values())


def policy_applies_to(policy, employee: str) -> bool:
	return any(e.name == employee for e in get_applicable_employees(policy))


# ---------------------------------------------------------------------- rounds


def start_round(policy, round_name: str) -> None:
	"""Point the policy at a new round and sync. Older open rows are superseded by the sync."""
	policy.db_set({"current_round": round_name, "round_started_on": today()}, update_modified=False)
	sync_policy(policy)


def sync_policy(policy, employees: list[str] | None = None) -> dict:
	"""Create missing Pending rows for the current round; supersede open rows from older rounds."""
	if isinstance(policy, str):
		policy = frappe.get_doc(POLICY, policy)

	if policy.status != "Published" or not policy.requires_ack or not policy.current_round:
		return {
			"created": 0,
			"superseded": _supersede_open(policy.name, keep_round=None, employees=employees),
		}

	result = sync_rows(
		doctype=POLICY,
		name=policy.name,
		title=policy.title,
		version=policy.version,
		round_name=policy.current_round,
		round_started_on=policy.round_started_on,
		company=policy.company,
		applicable={e.name: e for e in get_applicable_employees(policy)},
		employees=employees,
		previously_acknowledged=set(
			frappe.get_all(
				"Document Acknowledgement",
				filters={"document_type": POLICY, "document_name": policy.name, "status": "Acknowledged"},
				pluck="employee",
			)
		),
		annual=policy.current_round.isdigit(),
	)
	result["superseded"] += _supersede_open(policy.name, keep_round=policy.current_round, employees=employees)
	return result


def sync_rows(
	doctype: str,
	name: str,
	title: str,
	version: int,
	round_name: str,
	round_started_on,
	company: str,
	applicable: dict,
	employees: list[str] | None,
	previously_acknowledged: set[str],
	annual: bool = False,
) -> dict:
	"""Shared by policies and job descriptions: make the rows for one document's round match `applicable`.

	Creates a Pending row for each covered employee without one, and supersedes open rows of employees the
	document no longer covers (moved department, changed designation, role removed).
	"""
	due_days = cint(get_settings(company).ack_due_days) or 7
	if employees is not None:
		applicable = {k: v for k, v in applicable.items() if k in employees}

	existing = {
		r.employee: r
		for r in frappe.get_all(
			"Document Acknowledgement",
			filters={"document_type": doctype, "document_name": name, "round": round_name},
			fields=["name", "employee", "status"],
		)
	}

	created = 0
	for employee, e in applicable.items():
		if employee in existing:
			continue
		joined_recently = e.date_of_joining and getdate(e.date_of_joining) >= getdate(
			round_started_on or today()
		)
		if joined_recently:
			reason = "New Hire"
		elif employee in previously_acknowledged:
			reason = "Annual" if annual else "New Version"
		else:
			reason = "Newly Applicable"
		start = max(getdate(today()), getdate(e.date_of_joining or today()))
		frappe.get_doc(
			{
				"doctype": "Document Acknowledgement",
				"employee": employee,
				"document_type": doctype,
				"document_name": name,
				"document_title": title,
				"document_version": version,
				"round": round_name,
				"reason": reason,
				"status": "Pending",
				"due_date": add_days(start, due_days),
			}
		).insert(ignore_permissions=True)
		created += 1

	stale = [
		r.name
		for emp, r in existing.items()
		if emp not in applicable and r.status in OPEN and (employees is None or emp in employees)
	]
	for row in stale:
		frappe.db.set_value("Document Acknowledgement", row, "status", "Superseded")
	return {"created": created, "superseded": len(stale)}


def _supersede_open(policy_name: str, keep_round: str | None, employees: list[str] | None) -> int:
	filters = {"document_type": POLICY, "document_name": policy_name, "status": ("in", OPEN)}
	if keep_round:
		filters["round"] = ("!=", keep_round)
	if employees is not None:
		filters["employee"] = ("in", employees)
	names = frappe.get_all("Document Acknowledgement", filters=filters, pluck="name")
	for name in names:
		frappe.db.set_value("Document Acknowledgement", name, "status", "Superseded")
	return len(names)


def sync_employee(employee: str) -> None:
	"""Bring one employee up to date with every published policy of their company."""
	company = frappe.db.get_value("Employee", employee, "company")
	for name in frappe.get_all(POLICY, filters={"company": company, "status": "Published"}, pluck="name"):
		sync_policy(frappe.get_doc(POLICY, name), employees=[employee])

	from hrms.hr_documents.job_descriptions.acknowledgement import sync_employee as sync_employee_jds

	sync_employee_jds(employee, company)


def on_employee_change(doc, method=None) -> None:
	"""Employee hook: new hires and moves between departments or designations."""
	if doc.status != "Active" or not frappe.db.exists("HR Document Settings", doc.company):
		return
	before = doc.get_doc_before_save() if method == "on_update" else None
	if before and before.user_id != doc.user_id:
		for name in frappe.get_all(
			"Document Acknowledgement", filters={"employee": doc.name, "status": ("in", OPEN)}, pluck="name"
		):
			frappe.db.set_value("Document Acknowledgement", name, "user", doc.user_id)
	if before and all(
		before.get(f) == doc.get(f) for f in ("department", "designation", "status", "user_id")
	):
		return
	sync_employee(doc.name)


def start_annual_rounds() -> None:
	"""Daily: from the company's annual month on, start this year's round once per policy."""
	year = getdate(today()).year
	month = getdate(today()).month
	for company in frappe.get_all("HR Document Settings", fields=["name", "annual_ack_month"]):
		annual_month = MONTHS.index(company.annual_ack_month) + 1 if company.annual_ack_month in MONTHS else 1
		if month < annual_month:
			continue
		for p in frappe.get_all(
			POLICY,
			filters={"company": company.name, "status": "Published", "requires_ack": 1, "annual_reack": 1},
			fields=["name", "round_started_on", "current_round"],
		):
			if p.current_round == str(year):
				continue
			# A round that already started this year (e.g. a new version) counts for this year.
			if p.round_started_on and getdate(p.round_started_on).year >= year:
				continue
			start_round(frappe.get_doc(POLICY, p.name), str(year))


def sync_all() -> None:
	"""Daily safety net: catches new hires, role changes and anything the hooks missed."""
	for name in frappe.get_all(POLICY, filters={"status": "Published", "requires_ack": 1}, pluck="name"):
		sync_policy(frappe.get_doc(POLICY, name))

	from hrms.hr_documents.job_descriptions.acknowledgement import sync_all as sync_all_jds

	sync_all_jds()


def mark_overdue() -> None:
	for name in frappe.get_all(
		"Document Acknowledgement", filters={"status": "Pending", "due_date": ("<", today())}, pluck="name"
	):
		frappe.db.set_value("Document Acknowledgement", name, "status", "Overdue")


# ---------------------------------------------------------------------- acknowledging


def acknowledge(name: str, method: str = "Portal") -> None:
	"""Record that the signed-in employee has read the document. Only the employee themselves can."""
	ack = frappe.get_doc("Document Acknowledgement", name)
	# Check the employee's current user, not the copy on the row: HR may link the account later.
	if frappe.db.get_value("Employee", ack.employee, "user_id") != frappe.session.user:
		frappe.throw(_("You can only acknowledge your own documents."), frappe.PermissionError)
	if ack.status == "Acknowledged":
		return
	if ack.status == "Superseded":
		frappe.throw(_("This acknowledgement is no longer needed. Refresh the page."))
	ack.db_set(
		{
			"user": frappe.session.user,
			"status": "Acknowledged",
			"acknowledged_on": now_datetime(),
			"method": method,
			"ip_address": getattr(frappe.local, "request_ip", None),
		}
	)
