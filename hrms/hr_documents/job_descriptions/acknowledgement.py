"""Acknowledgement rounds for job descriptions.

Every active employee whose designation matches an Approved Job Description owes one acknowledgement of
that version. Approving a new version supersedes the old record, so open rows for older versions are
superseded and everyone in the designation gets a new Pending row.
"""

import frappe

from hrms.hr_documents.policies.acknowledgement import OPEN, _active_employees, sync_rows

JD = "Job Description"


def get_applicable_employees(jd) -> list[frappe._dict]:
	return _active_employees(jd.company, designation=jd.designation)


def sync_jd(jd, employees: list[str] | None = None) -> dict:
	if isinstance(jd, str):
		jd = frappe.get_doc(JD, jd)

	if jd.status != "Approved" or not jd.requires_ack or not jd.current_round:
		return {"created": 0, "superseded": _supersede(names=[jd.name], employees=employees)}

	versions = frappe.get_all(
		JD, filters={"company": jd.company, "designation": jd.designation}, pluck="name"
	)
	result = sync_rows(
		doctype=JD,
		name=jd.name,
		title=jd.designation,
		version=jd.version,
		round_name=jd.current_round,
		round_started_on=jd.round_started_on,
		company=jd.company,
		applicable={e.name: e for e in get_applicable_employees(jd)},
		employees=employees,
		previously_acknowledged=set(
			frappe.get_all(
				"Document Acknowledgement",
				filters={"document_type": JD, "document_name": ("in", versions), "status": "Acknowledged"},
				pluck="employee",
			)
		),
	)
	result["superseded"] += _supersede(names=[v for v in versions if v != jd.name], employees=employees)
	return result


def _supersede(names: list[str], employees: list[str] | None) -> int:
	if not names:
		return 0
	filters = {"document_type": JD, "document_name": ("in", names), "status": ("in", OPEN)}
	if employees is not None:
		filters["employee"] = ("in", employees)
	rows = frappe.get_all("Document Acknowledgement", filters=filters, pluck="name")
	for row in rows:
		frappe.db.set_value("Document Acknowledgement", row, "status", "Superseded")
	return len(rows)


def sync_employee(employee: str, company: str) -> None:
	"""An employee joined, moved designation or left: bring their job description rows up to date."""
	for name in frappe.get_all(JD, filters={"company": company, "status": "Approved"}, pluck="name"):
		sync_jd(frappe.get_doc(JD, name), employees=[employee])


def sync_all() -> None:
	for name in frappe.get_all(JD, filters={"status": "Approved", "requires_ack": 1}, pluck="name"):
		sync_jd(frappe.get_doc(JD, name))


def current_job_description(company: str, designation: str | None) -> str | None:
	if not designation:
		return None
	return frappe.db.get_value(
		JD, {"company": company, "designation": designation, "status": "Approved"}, "name"
	)
