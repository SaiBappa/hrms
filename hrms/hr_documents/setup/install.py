"""Install and migrate hooks. Everything here is idempotent: it never overwrites records HR has edited."""

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from hrms.hr_documents.setup import maldives, policy_pack

ROLES = ("Department Head", "Director")
WORKFLOW_NAME = "Employee Contract Approval"

# Employee fields the generator reads. Created only when the site does not already have them.
EMPLOYEE_FIELDS = [
	{
		"fieldname": "nationality",
		"fieldtype": "Link",
		"label": "Nationality",
		"options": "Country",
		"insert_after": "valid_upto",
	},
	{
		"fieldname": "work_permit_number",
		"fieldtype": "Data",
		"label": "Work Permit No.",
		"insert_after": "nationality",
	},
	{
		"fieldname": "work_permit_expiry_date",
		"fieldtype": "Date",
		"label": "Work Permit Expiry",
		"insert_after": "work_permit_number",
	},
	{
		"fieldname": "visa_number",
		"fieldtype": "Data",
		"label": "Visa No.",
		"insert_after": "work_permit_expiry_date",
	},
	{
		"fieldname": "visa_expiry_date",
		"fieldtype": "Date",
		"label": "Visa Expiry",
		"insert_after": "visa_number",
	},
]

CATEGORY_BY_EMPLOYMENT_TYPE = {
	"Full-time": "Permanent",
	"Part-time": "Permanent",
	"Probation": "Permanent",
	"Contract": "Fixed-term",
	"Apprentice": "Fixed-term",
	"Intern": "Temporary",
	"Piecework": "Temporary",
	"Commission": "Fixed-term",
}

STATES = [
	# state, docstatus, role allowed to edit, style
	("Draft", 0, "HR User", ""),
	("HR Review", 0, "HR Manager", "Warning"),
	("Department Head Review", 0, "Department Head", "Warning"),
	("Director Review", 0, "Director", "Warning"),
	("Approved", 1, "HR User", "Primary"),
	("Sent for Signature", 1, "HR User", "Info"),
	("Signed", 1, "HR User", "Info"),
	("Active", 1, "HR Manager", "Success"),
	("Expired", 1, "HR Manager", "Inverse"),
	("Superseded", 1, "HR Manager", "Inverse"),
	("Terminated", 1, "HR Manager", "Danger"),
	("Cancelled", 2, "HR Manager", "Danger"),
]

SYSTEM_STATES = ("Active", "Expired", "Superseded")

TRANSITIONS = [
	# state, action, next state, role, condition
	("Draft", "Submit for Review", "HR Review", "HR User", None),
	("HR Review", "Approve", "Department Head Review", "HR Manager", None),
	("HR Review", "Reject", "Draft", "HR Manager", None),
	(
		"Department Head Review",
		"Approve",
		"Director Review",
		"Department Head",
		"doc.requires_director_approval",
	),
	(
		"Department Head Review",
		"Approve",
		"Approved",
		"Department Head",
		"not doc.requires_director_approval",
	),
	("Department Head Review", "Reject", "Draft", "Department Head", None),
	("Director Review", "Approve", "Approved", "Director", None),
	("Director Review", "Reject", "Draft", "Director", None),
	("Approved", "Send for Signature", "Sent for Signature", "HR User", None),
	("Approved", "Mark Signed", "Signed", "HR User", "doc.signed_file"),
	("Sent for Signature", "Mark Signed", "Signed", "HR User", "doc.signed_file"),
	("Active", "Terminate", "Terminated", "HR Manager", "doc.termination_reason"),
	("Approved", "Cancel", "Cancelled", "HR Manager", None),
	("Sent for Signature", "Cancel", "Cancelled", "HR Manager", None),
]


POLICY_WORKFLOW_NAME = "HR Policy Approval"

POLICY_STATES = [
	("Draft", 0, "HR Manager", ""),
	("Owner Review", 0, "HR Manager", "Warning"),
	("Management Approval", 0, "Director", "Warning"),
	("Published", 0, "HR Manager", "Success"),
	("Under Review", 0, "HR Manager", "Info"),
	("Retired", 0, "HR Manager", "Inverse"),
]

POLICY_TRANSITIONS = [
	("Draft", "Submit for Review", "Owner Review", "HR Manager", None),
	("Owner Review", "Approve", "Management Approval", "HR Manager", None),
	("Owner Review", "Reject", "Draft", "HR Manager", None),
	("Management Approval", "Approve", "Published", "Director", None),
	("Management Approval", "Reject", "Draft", "Director", None),
	("Published", "Start Review", "Under Review", "HR Manager", None),
	("Under Review", "Submit for Review", "Owner Review", "HR Manager", None),
	("Under Review", "Confirm Unchanged", "Published", "HR Manager", None),
	("Published", "Retire", "Retired", "HR Manager", None),
	("Retired", "Reopen", "Draft", "HR Manager", None),
]


JD_WORKFLOW_NAME = "Job Description Approval"

JD_STATES = [
	("Draft", 0, "HR User", ""),
	("HR Review", 0, "HR Manager", "Warning"),
	("Department Head Review", 0, "Department Head", "Warning"),
	("Approved", 0, "HR Manager", "Success"),
	("Superseded", 0, "HR Manager", "Inverse"),
]

JD_TRANSITIONS = [
	("Draft", "Submit for Review", "HR Review", "HR User", None),
	("Draft", "Submit for Review", "HR Review", "HR Manager", None),
	("HR Review", "Approve", "Department Head Review", "HR Manager", None),
	("HR Review", "Reject", "Draft", "HR Manager", None),
	("Department Head Review", "Approve", "Approved", "Department Head", None),
	("Department Head Review", "Reject", "Draft", "Department Head", None),
]


def before_install():
	create_roles()


def after_install():
	setup()


def after_migrate():
	setup()


def setup():
	create_roles()
	create_employee_fields()
	create_workflow()
	install_maldives_pack()
	create_company_settings()
	install_policy_pack()


def create_roles():
	for role in ROLES:
		if not frappe.db.exists("Role", role):
			frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": 1}).insert(
				ignore_permissions=True
			)


def create_employee_fields():
	meta = frappe.get_meta("Employee")
	missing = [f for f in EMPLOYEE_FIELDS if not meta.has_field(f["fieldname"])]
	if missing:
		create_custom_fields({"Employee": missing}, ignore_validate=True)


def create_workflow():
	_create_workflow(WORKFLOW_NAME, "Employee Contract", STATES, TRANSITIONS, SYSTEM_STATES)
	_create_workflow(POLICY_WORKFLOW_NAME, "HR Policy", POLICY_STATES, POLICY_TRANSITIONS, ())
	# Superseded is set when the next version is approved, not through a transition.
	_create_workflow(JD_WORKFLOW_NAME, "Job Description", JD_STATES, JD_TRANSITIONS, ("Superseded",))


def _create_workflow(name, doctype, states, transitions, system_states):
	if frappe.db.exists("Workflow", name):
		return

	for state, _docstatus, _role, style in states:
		if not frappe.db.exists("Workflow State", state):
			frappe.get_doc(
				{"doctype": "Workflow State", "workflow_state_name": state, "style": style}
			).insert(ignore_permissions=True)
	for action in {t[1] for t in transitions}:
		if not frappe.db.exists("Workflow Action Master", action):
			frappe.get_doc({"doctype": "Workflow Action Master", "workflow_action_name": action}).insert(
				ignore_permissions=True
			)

	workflow = frappe.get_doc(
		{
			"doctype": "Workflow",
			"workflow_name": name,
			"document_type": doctype,
			"workflow_state_field": "status",
			"is_active": 1,
			"send_email_alert": 1,
			"override_status": 1,
		}
	)
	for state, docstatus, role, _style in states:
		workflow.append(
			"states",
			{
				"state": state,
				"doc_status": str(docstatus),
				"allow_edit": role,
				# Set by the system (activation, expiry, renewal), not reached through a transition.
				"is_optional_state": int(state in system_states),
			},
		)
	for state, action, next_state, role, condition in transitions:
		workflow.append(
			"transitions",
			{
				"state": state,
				"action": action,
				"next_state": next_state,
				"allowed": role,
				"allow_self_approval": 1,
				"condition": condition,
			},
		)
	workflow.insert(ignore_permissions=True)


def install_maldives_pack():
	if not frappe.db.exists("Country", "Maldives"):
		return

	if not frappe.db.exists("Jurisdiction", maldives.JURISDICTION["jurisdiction_name"]):
		frappe.get_doc({"doctype": "Jurisdiction", **maldives.JURISDICTION}).insert(ignore_permissions=True)

	for code, title, residency, condition, body in maldives.CLAUSES:
		if frappe.db.exists("Contract Clause", code):
			continue
		frappe.get_doc(
			{
				"doctype": "Contract Clause",
				"clause_code": code,
				"title": title,
				"jurisdiction": "Maldives",
				"residency": residency,
				"condition": condition,
				"body": body,
				"status": "Published",
			}
		).insert(ignore_permissions=True)

	for template in maldives.templates():
		if frappe.db.exists("Contract Template", template["template_name"]):
			continue
		# Installed as Draft on purpose: HR publishes each template after legal review.
		frappe.get_doc({"doctype": "Contract Template", "status": "Draft", **template}).insert(
			ignore_permissions=True
		)


def create_company_settings():
	if not frappe.db.exists("Jurisdiction", "Maldives"):
		return
	employment_types = set(frappe.get_all("Employment Type", pluck="name"))
	for company in frappe.get_all(
		"Company", filters={"country": "Maldives"}, fields=["name", "default_letter_head"]
	):
		if frappe.db.exists("HR Document Settings", company.name):
			continue
		settings = frappe.get_doc(
			{
				"doctype": "HR Document Settings",
				"company": company.name,
				"default_jurisdiction": "Maldives",
				"letter_head": company.default_letter_head,
				"default_notice_period_days": 30,
			}
		)
		for employment_type, category in CATEGORY_BY_EMPLOYMENT_TYPE.items():
			if employment_type in employment_types:
				settings.append(
					"category_map", {"employment_type": employment_type, "contract_category": category}
				)
		settings.insert(ignore_permissions=True)


def install_policy_pack(companies: list[str] | None = None):
	"""Starter policies as Draft for every company that uses HR Documents."""
	companies = companies or frappe.get_all("HR Document Settings", pluck="name")
	for company in companies:
		existing = set(frappe.get_all("HR Policy", filters={"company": company}, pluck="policy_code"))
		for policy in policy_pack.POLICIES:
			if policy["code"] in existing:
				continue
			frappe.get_doc(policy_pack.policy_doc(policy, company)).insert(ignore_permissions=True)
