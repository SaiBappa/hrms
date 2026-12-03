"""Endpoints for the employee self-service page (/my-documents).

Employees have no desk permission on contracts or policies, so every endpoint here finds the employee
from the signed-in user and returns only that employee's documents.
"""

import frappe
from frappe import _

from hrms.hr_documents.policies.acknowledgement import acknowledge as _acknowledge
from hrms.hr_documents.policies.acknowledgement import get_applicable_employees

CONTRACT_VISIBLE = (
	"Approved",
	"Sent for Signature",
	"Signed",
	"Active",
	"Expired",
	"Superseded",
	"Terminated",
)
OPEN = ("Pending", "Overdue")


def current_employee(throw: bool = True) -> frappe._dict | None:
	if frappe.session.user == "Guest":
		frappe.throw(_("Please log in."), frappe.AuthenticationError)
	employee = frappe.db.get_value(
		"Employee",
		{"user_id": frappe.session.user, "status": ("!=", "Left")},
		["name", "employee_name", "company", "designation", "department"],
		as_dict=True,
	)
	if not employee and throw:
		frappe.throw(_("Your user account is not linked to an employee record. Contact HR."))
	return employee


@frappe.whitelist()
def get_my_documents() -> dict:
	employee = current_employee()
	return {
		"employee": employee,
		"contracts": _contracts(employee.name),
		"letters": frappe.get_all(
			"Appointment Letter",
			filters={"employee": employee.name, "docstatus": ("<", 2)},
			fields=["name", "appointment_date", "letter_date"],
			order_by="appointment_date desc",
		)
		if frappe.get_meta("Appointment Letter").has_field("employee")
		else [],
		"policies": _policies(employee),
		"job_descriptions": _job_descriptions(employee),
	}


def _contracts(employee: str) -> list[dict]:
	return frappe.get_all(
		"Employee Contract",
		filters={"employee": employee, "docstatus": 1, "status": ("in", CONTRACT_VISIBLE)},
		fields=[
			"name",
			"status",
			"contract_category",
			"contract_type",
			"start_date",
			"end_date",
			"designation",
			"pdf_file",
			"docx_file",
			"signed_file",
		],
		order_by="start_date desc",
	)


def _policies(employee: frappe._dict) -> list[dict]:
	policies = frappe.get_all(
		"HR Policy",
		filters={"company": employee.company, "status": "Published"},
		fields=["name", "title", "summary", "category", "version", "current_round", "requires_ack"],
		order_by="category asc, title asc",
	)
	acks = {}
	for row in frappe.get_all(
		"Document Acknowledgement",
		filters={"employee": employee.name, "document_type": "HR Policy", "status": ("!=", "Superseded")},
		fields=["name", "document_name", "round", "status", "due_date", "acknowledged_on"],
		order_by="creation desc",
	):
		acks.setdefault((row.document_name, row.round), row)

	result = []
	for p in policies:
		doc = frappe.get_cached_doc("HR Policy", p.name)
		if not any(e.name == employee.name for e in get_applicable_employees(doc)):
			continue
		ack = acks.get((p.name, p.current_round))
		result.append(
			{
				**p,
				"kind": "policy",
				"ack": ack.name if ack else None,
				"ack_status": ack.status if ack else ("Not Required" if not p.requires_ack else None),
				"due_date": ack.due_date if ack else None,
				"acknowledged_on": ack.acknowledged_on if ack else None,
			}
		)
	order = {"Overdue": 0, "Pending": 1}
	result.sort(key=lambda r: (order.get(r["ack_status"], 2), r["category"], r["title"]))
	return result


def _job_descriptions(employee: frappe._dict) -> list[dict]:
	"""The approved job description for the employee's designation, with its acknowledgement."""
	if not employee.designation:
		return []
	rows = frappe.get_all(
		"Job Description",
		filters={"company": employee.company, "designation": employee.designation, "status": "Approved"},
		fields=["name", "designation", "purpose", "version", "current_round", "requires_ack"],
	)
	result = []
	for jd in rows:
		ack = frappe.db.get_value(
			"Document Acknowledgement",
			{
				"employee": employee.name,
				"document_type": "Job Description",
				"document_name": jd.name,
				"round": jd.current_round,
				"status": ("!=", "Superseded"),
			},
			["name", "status", "due_date", "acknowledged_on"],
			as_dict=True,
		)
		result.append(
			{
				"kind": "jd",
				"name": jd.name,
				"title": jd.designation,
				"summary": jd.purpose,
				"category": _("Job Description"),
				"version": jd.version,
				"ack": ack.name if ack else None,
				"ack_status": ack.status if ack else ("Not Required" if not jd.requires_ack else None),
				"due_date": ack.due_date if ack else None,
				"acknowledged_on": ack.acknowledged_on if ack else None,
			}
		)
	return result


def _own_job_description(name: str):
	employee = current_employee()
	jd = frappe.get_doc("Job Description", name)
	if jd.company != employee.company or jd.status != "Approved" or jd.designation != employee.designation:
		frappe.throw(_("This job description is not available to you."), frappe.PermissionError)
	return jd


@frappe.whitelist()
def get_job_description(name: str) -> dict:
	from hrms.hr_documents.job_descriptions.render import render_jd_html

	jd = _own_job_description(name)
	return {
		"name": jd.name,
		"title": jd.designation,
		"version": jd.version,
		"effective_date": jd.effective_date,
		"body": render_jd_html(jd),
	}


def _own_policy(name: str):
	employee = current_employee()
	policy = frappe.get_doc("HR Policy", name)
	if (
		policy.company != employee.company
		or policy.status != "Published"
		or not any(e.name == employee.name for e in get_applicable_employees(policy))
	):
		frappe.throw(_("This policy is not available to you."), frappe.PermissionError)
	return policy


@frappe.whitelist()
def get_policy(name: str) -> dict:
	policy = _own_policy(name)
	return {
		"name": policy.name,
		"title": policy.title,
		"version": policy.version,
		"effective_date": policy.effective_date,
		"body": policy.body,
	}


@frappe.whitelist(methods=["POST"])
def acknowledge(ack: str) -> dict:
	_acknowledge(ack, method="Portal")
	return {"ok": True}


@frappe.whitelist()
def download(kind: str, name: str, fmt: str = "pdf") -> None:
	"""Stream a document the signed-in employee owns. kind: contract | policy | jd | letter."""
	if fmt not in ("pdf", "docx"):
		frappe.throw(_("Unknown format."))
	employee = current_employee()

	if kind == "contract":
		row = frappe.db.get_value(
			"Employee Contract",
			{"name": name, "employee": employee.name, "docstatus": 1, "status": ("in", CONTRACT_VISIBLE)},
			["pdf_file", "docx_file", "signed_file"],
			as_dict=True,
		)
		if not row:
			raise frappe.PermissionError
		file_url = row.signed_file if fmt == "pdf" and row.signed_file else row.get(f"{fmt}_file")
		if not file_url:
			frappe.throw(_("This file is not ready yet. Ask HR to regenerate it."))
		file = frappe.get_doc("File", {"file_url": file_url})
		_send(file.file_name, file.get_content())

	elif kind == "policy":
		policy = _own_policy(name)
		base = f"{policy.policy_code} {policy.title} v{policy.version}"
		if fmt == "pdf":
			_send(f"{base}.pdf", _print_pdf("HR Policy", policy.name, "HR Policy"))
		else:
			from hrms.hr_documents.contracts.files import html_to_docx

			_send(f"{base}.docx", html_to_docx(policy.body, policy.company, title=policy.title))

	elif kind == "jd":
		jd = _own_job_description(name)
		base = f"Job Description - {jd.designation} v{jd.version}"
		if fmt == "pdf":
			_send(f"{base}.pdf", _print_pdf("Job Description", jd.name, "Job Description"))
		else:
			from hrms.hr_documents.contracts.files import html_to_docx
			from hrms.hr_documents.job_descriptions.render import render_jd_html

			_send(f"{base}.docx", html_to_docx(render_jd_html(jd), jd.company, title=jd.designation))

	elif kind == "letter":
		if not frappe.db.exists("Appointment Letter", {"name": name, "employee": employee.name}):
			raise frappe.PermissionError
		_send(f"{name}.pdf", _print_pdf("Appointment Letter", name, None))

	else:
		frappe.throw(_("Unknown document type."))


def _print_pdf(doctype: str, name: str, print_format: str | None) -> bytes:
	# The employee is allowed this document (checked by the caller) but has no desk print permission.
	frappe.flags.ignore_print_permissions = True
	try:
		return frappe.get_print(doctype, name, print_format=print_format, as_pdf=True)
	finally:
		frappe.flags.ignore_print_permissions = False


def _send(filename: str, content: bytes) -> None:
	frappe.local.response.filename = filename
	frappe.local.response.filecontent = content
	frappe.local.response.type = "download"
