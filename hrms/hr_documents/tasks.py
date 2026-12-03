"""Daily jobs for contracts (activation, expiry, reminders) and policies (rounds, overdue, reminders)."""

import frappe
from frappe import _
from frappe.utils import add_days, cint, date_diff, formatdate, get_link_to_form, getdate, today


def daily():
	activate_signed_contracts()
	expire_contracts()
	send_reminders()
	policy_daily()


def policy_daily():
	from hrms.hr_documents.policies import acknowledgement

	acknowledgement.start_annual_rounds()
	acknowledgement.sync_all()
	acknowledgement.mark_overdue()
	send_acknowledgement_reminders()
	send_policy_review_reminders()


def activate_signed_contracts():
	for name in frappe.get_all(
		"Employee Contract",
		filters={"docstatus": 1, "status": "Signed", "start_date": ("<=", today())},
		pluck="name",
	):
		frappe.get_doc("Employee Contract", name).activate()


def expire_contracts():
	for row in frappe.get_all(
		"Employee Contract",
		filters={"docstatus": 1, "status": "Active", "end_date": ("<", today())},
		fields=["name", "end_date"],
	):
		frappe.db.set_value("Employee Contract", row.name, {"status": "Expired", "ended_on": row.end_date})


# ---------------------------------------------------------------------- reminders


def _days(value: str | None, default: str) -> set[int]:
	result = set()
	for part in (value or default).split(","):
		part = part.strip()
		if part.isdigit():
			result.add(int(part))
	return result


def _hr_users(company: str) -> list[str]:
	users = frappe.get_all(
		"Has Role",
		filters={"role": "HR Manager", "parenttype": "User"},
		pluck="parent",
		distinct=True,
	)
	enabled = frappe.get_all(
		"User", filters={"name": ("in", users), "enabled": 1, "user_type": "System User"}, pluck="name"
	)
	return [u for u in enabled if u not in ("Administrator", "Guest")]


def _manager_user(employee: str) -> str | None:
	reports_to = frappe.db.get_value("Employee", employee, "reports_to")
	return frappe.db.get_value("Employee", reports_to, "user_id") if reports_to else None


def notify(users: list[str], subject: str, message: str, doctype: str, name: str) -> None:
	users = sorted({u for u in users if u})
	if not users:
		return
	for user in users:
		frappe.get_doc(
			{
				"doctype": "Notification Log",
				"for_user": user,
				"type": "Alert",
				"document_type": doctype,
				"document_name": name,
				"subject": subject,
				"email_content": message,
			}
		).insert(ignore_permissions=True)
	frappe.sendmail(
		recipients=users,
		subject=subject,
		message=f"{message}<p>{get_link_to_form(doctype, name)}</p>",
		reference_doctype=doctype,
		reference_name=name,
		now=False,
	)


def send_reminders():
	settings_by_company = {
		s.name: s
		for s in frappe.get_all(
			"HR Document Settings",
			fields=["name", "expiry_reminder_days", "passport_reminder_days", "probation_reminder_days"],
		)
	}
	if not settings_by_company:
		return
	_contract_reminders(settings_by_company)
	_document_reminders(settings_by_company)


def _contract_reminders(settings_by_company: dict) -> None:
	contracts = frappe.get_all(
		"Employee Contract",
		filters={
			"docstatus": 1,
			"status": ("in", ("Active", "Signed")),
			"company": ("in", list(settings_by_company)),
		},
		fields=["name", "employee", "employee_name", "company", "end_date", "probation_end_date"],
	)
	for c in contracts:
		settings = settings_by_company[c.company]
		recipients = [*_hr_users(c.company), _manager_user(c.employee)]

		if c.end_date:
			days = date_diff(c.end_date, today())
			if days in _days(settings.expiry_reminder_days, "90,60,30,7"):
				notify(
					recipients,
					_("Contract for {0} ends in {1} days").format(c.employee_name, days),
					_("The contract ends on {0}. Renew it or plan the exit.").format(formatdate(c.end_date)),
					"Employee Contract",
					c.name,
				)

		if c.probation_end_date:
			days = date_diff(c.probation_end_date, today())
			if days == cint(settings.probation_reminder_days or 14):
				notify(
					recipients,
					_("Probation for {0} ends in {1} days").format(c.employee_name, days),
					_("Probation ends on {0}. Confirm the employment or act before then.").format(
						formatdate(c.probation_end_date)
					),
					"Employee Contract",
					c.name,
				)


def _document_reminders(settings_by_company: dict) -> None:
	"""Work permit, visa and passport expiry, read from the Employee record (the current documents)."""
	meta = frappe.get_meta("Employee")
	checks = [
		(field, label, key)
		for field, label, key in (
			("work_permit_expiry_date", _("Work permit"), "expiry_reminder_days"),
			("visa_expiry_date", _("Visa"), "expiry_reminder_days"),
			("valid_upto", _("Passport"), "passport_reminder_days"),
		)
		if meta.has_field(field)
	]
	if not checks:
		return

	fields = ["name", "employee_name", "company", *[c[0] for c in checks]]
	if meta.has_field("nationality"):
		fields.append("nationality")
	employees = frappe.get_all(
		"Employee",
		filters={"status": "Active", "company": ("in", list(settings_by_company))},
		fields=fields,
	)
	for e in employees:
		settings = settings_by_company[e.company]
		for field, label, key in checks:
			if not e.get(field):
				continue
			days = date_diff(e.get(field), today())
			defaults = "180,90" if key == "passport_reminder_days" else "90,60,30,7"
			if days not in _days(settings.get(key), defaults):
				continue
			recipients = _hr_users(e.company)
			if field == "valid_upto":
				recipients.append(frappe.db.get_value("Employee", e.name, "user_id"))
			notify(
				recipients,
				_("{0} for {1} expires in {2} days").format(label, e.employee_name, days),
				_("{0} expires on {1}.").format(label, formatdate(e.get(field))),
				"Employee",
				e.name,
			)


# ---------------------------------------------------------------------- policies


def send_acknowledgement_reminders():
	"""Remind on the due date and a week after; escalate to manager and HR after the escalation period."""
	settings = {
		s.name: s for s in frappe.get_all("HR Document Settings", fields=["name", "ack_escalation_days"])
	}
	rows = frappe.get_all(
		"Document Acknowledgement",
		filters={"status": ("in", ("Pending", "Overdue")), "due_date": ("<=", today())},
		fields=["name", "employee", "employee_name", "user", "company", "document_title", "due_date"],
	)
	for r in rows:
		late = date_diff(today(), r.due_date)
		escalate_after = cint((settings.get(r.company) or {}).get("ack_escalation_days")) or 14
		link = "/my-documents"
		if late in (0, 7):
			notify(
				[r.user],
				_("Please read and acknowledge: {0}").format(r.document_title),
				_("Open <a href='{0}'>My Documents</a>, read the document and click Acknowledge.").format(
					link
				),
				"Document Acknowledgement",
				r.name,
			)
		if late == escalate_after:
			notify(
				[*_hr_users(r.company), _manager_user(r.employee)],
				_("{0} has not acknowledged {1}").format(r.employee_name, r.document_title),
				_("The acknowledgement was due on {0}, {1} days ago.").format(formatdate(r.due_date), late),
				"Document Acknowledgement",
				r.name,
			)


def send_policy_review_reminders():
	for company in frappe.get_all("HR Document Settings", fields=["name", "policy_review_reminder_days"]):
		days_before = cint(company.policy_review_reminder_days) or 30
		review_on = add_days(today(), days_before)
		for p in frappe.get_all(
			"HR Policy",
			filters={"company": company.name, "status": "Published", "next_review_date": review_on},
			fields=["name", "title", "policy_owner", "next_review_date"],
		):
			notify(
				[p.policy_owner or "", *_hr_users(company.name)],
				_("Policy review due: {0}").format(p.title),
				_("{0} is due for review on {1}. Use Actions → Start Review on the policy.").format(
					p.title, formatdate(p.next_review_date)
				),
				"HR Policy",
				p.name,
			)
