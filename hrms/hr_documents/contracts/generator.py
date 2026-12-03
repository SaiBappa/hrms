"""Build draft Employee Contracts from Employee records, one at a time or in bulk."""

import frappe
from frappe import _
from frappe.utils import add_months, cint, flt, getdate, month_diff, today

from hrms.hr_documents.job_descriptions.acknowledgement import current_job_description

CATEGORIES = ("Temporary", "Fixed-term", "Permanent")
OPEN_STATES = (
	"Draft",
	"HR Review",
	"Department Head Review",
	"Director Review",
	"Approved",
	"Sent for Signature",
	"Signed",
	"Active",
)
BULK_SYNC_LIMIT = 20

# Employee fields this app reads when they exist. Some sites add them as custom fields under these names.
EMPLOYEE_FIELDS = {
	"nationality": "nationality",
	"work_permit_no": "work_permit_number",
	"work_permit_expiry": "work_permit_expiry_date",
	"visa_no": "visa_number",
	"visa_expiry": "visa_expiry_date",
	"basic_salary": "basic_salary",
	"food_allowance": "food_allowance",
	"accommodation": "accommodation",
	"contract_type": "contract_type",
}
# Custom Employee allowance fields copied into the contract's allowance table when present and non-zero.
EMPLOYEE_ALLOWANCE_FIELDS = (
	("phone_allowance", "Phone Allowance"),
	("attendance_allowance", "Attendance Allowance"),
	("transport_allowance", "Transport Allowance"),
)


def get_settings(company: str):
	settings = frappe.db.get_value("HR Document Settings", company, "*", as_dict=True)
	if not settings:
		frappe.throw(
			_("Set up {0} for company {1} first.").format(
				frappe.get_desk_link("HR Document Settings", company, show_title_with_name=False)
				if frappe.db.exists("HR Document Settings", company)
				else frappe.bold(_("HR Document Settings")),
				frappe.bold(company),
			),
			title=_("Settings Missing"),
		)
	settings.category_map = frappe.get_all(
		"Contract Category Map",
		filters={"parent": company, "parenttype": "HR Document Settings"},
		fields=["employment_type", "contract_category"],
	)
	return settings


def _employee_value(employee, key: str):
	fieldname = EMPLOYEE_FIELDS.get(key, key)
	if frappe.get_meta("Employee").has_field(fieldname):
		return employee.get(fieldname)
	return None


def get_residency(employee, jurisdiction) -> str:
	nationality = _employee_value(employee, "nationality")
	if nationality and nationality != jurisdiction.country:
		return "Foreign"
	return "Local"


def get_category(employee, settings) -> str:
	raw = (_employee_value(employee, "contract_type") or "").strip().lower().replace(" ", "-")
	for category in CATEGORIES:
		if raw == category.lower():
			return category
	for row in settings.category_map:
		if row.employment_type == employee.employment_type:
			return row.contract_category
	return "Permanent"


def find_template(company: str, jurisdiction: str, residency: str, category: str) -> str | None:
	"""Company-specific template first, then a shared one."""
	for company_filter in (company, ("is", "not set")):
		name = frappe.db.get_value(
			"Contract Template",
			{
				"company": company_filter,
				"jurisdiction": jurisdiction,
				"residency": residency,
				"contract_category": category,
				"status": "Published",
			},
			"name",
			order_by="version desc, modified desc",
		)
		if name:
			return name
	return None


def get_notice_days(jurisdiction, settings, start_date) -> int:
	served = max(month_diff(today(), start_date) - 1, 0) if start_date else 0
	rules = sorted(jurisdiction.notice_rules, key=lambda r: cint(r.min_service_months))
	applicable = [r for r in rules if cint(r.min_service_months) <= served]
	if applicable:
		return cint(applicable[-1].notice_days)
	return cint(settings.default_notice_period_days) or 30


def get_salary(employee) -> tuple[float, str | None]:
	"""Base pay from the latest submitted Salary Structure Assignment, else the Employee record."""
	ssa = frappe.db.get_value(
		"Salary Structure Assignment",
		{"employee": employee.name, "docstatus": 1, "from_date": ("<=", today())},
		["base", "currency"],
		as_dict=True,
		order_by="from_date desc",
	)
	if ssa and flt(ssa.base):
		return flt(ssa.base), ssa.currency
	return flt(_employee_value(employee, "basic_salary")), None


def build_contract(employee_name: str):
	"""Return an unsaved draft Employee Contract filled from everything already known."""
	employee = frappe.get_doc("Employee", employee_name)
	settings = get_settings(employee.company)
	jurisdiction = frappe.get_doc("Jurisdiction", settings.default_jurisdiction)

	residency = get_residency(employee, jurisdiction)
	category = get_category(employee, settings)
	template = find_template(employee.company, jurisdiction.name, residency, category)
	if not template:
		frappe.throw(
			_("No published Contract Template for {0} / {1} / {2}.").format(
				jurisdiction.name, residency, category
			),
			title=_("Template Missing"),
		)

	start_date = employee.date_of_joining or today()
	end_date = employee.get("contract_end_date") if category != "Permanent" else None
	basic, salary_currency = get_salary(employee)
	currency = (
		salary_currency
		or employee.get("salary_currency")
		or frappe.get_cached_value("Company", employee.company, "default_currency")
	)

	probation_max = cint(jurisdiction.probation_max_months)
	in_probation = bool(probation_max and getdate(add_months(start_date, probation_max)) > getdate(today()))

	doc = frappe.new_doc("Employee Contract")
	doc.update(
		{
			"employee": employee.name,
			"employee_name": employee.employee_name,
			"company": employee.company,
			"contract_type": "New",
			"status": "Draft",
			"residency": residency,
			"contract_category": category,
			"jurisdiction": jurisdiction.name,
			"contract_template": template,
			"designation": employee.designation,
			"job_description": current_job_description(employee.company, employee.designation),
			"department": employee.department,
			"employee_grade": employee.grade,
			"reports_to": employee.reports_to,
			"work_location": employee.branch
			or ", ".join(filter(None, [employee.company, jurisdiction.country])),
			"start_date": start_date,
			"end_date": end_date,
			"working_hours_per_week": flt(jurisdiction.max_weekly_hours) or 48,
			"work_days_per_week": cint(jurisdiction.work_days_per_week) or 6,
			"has_probation": int(in_probation),
			"probation_months": probation_max if in_probation else 0,
			"currency": currency,
			"basic_salary": basic,
			"payment_frequency": "Monthly",
			"notice_period_days": get_notice_days(jurisdiction, settings, start_date),
			"annual_leave_days": cint(jurisdiction.annual_leave_days) or 30,
			"letter_head": settings.letter_head,
		}
	)

	meta = frappe.get_meta("Employee")
	for fieldname, label in EMPLOYEE_ALLOWANCE_FIELDS:
		if meta.has_field(fieldname) and flt(employee.get(fieldname)):
			doc.append("allowances", {"allowance": label, "amount": flt(employee.get(fieldname))})

	food = flt(_employee_value(employee, "food_allowance"))
	if residency == "Foreign":
		doc.update(
			{
				"passport_no": employee.passport_number,
				"passport_expiry": employee.valid_upto,
				"work_permit_no": _employee_value(employee, "work_permit_no"),
				"work_permit_expiry": _employee_value(employee, "work_permit_expiry"),
				"visa_no": _employee_value(employee, "visa_no"),
				"visa_expiry": _employee_value(employee, "visa_expiry"),
				"accommodation": "Provided",
				"food_allowance": food,
				"food_provided": 0,
				"return_ticket": "End of Contract" if category != "Permanent" else "Every 2 Years",
				"medical_insurance_provider": employee.get("health_insurance_provider"),
				"deposit_paid_by": "Employer",
			}
		)
	elif food:
		doc.append("allowances", {"allowance": "Food Allowance", "amount": food})

	return doc


@frappe.whitelist()
def make_contract(employee: str) -> str:
	frappe.has_permission("Employee Contract", "create", throw=True)
	doc = build_contract(employee)
	doc.insert()
	return doc.name


@frappe.whitelist()
def get_employees_without_contract(company: str | None = None, department: str | None = None) -> list[dict]:
	frappe.has_permission("Employee Contract", "create", throw=True)
	filters = {"status": "Active"}
	if company:
		filters["company"] = company
	if department:
		filters["department"] = department

	covered = set(
		frappe.get_all(
			"Employee Contract",
			filters={"docstatus": ("<", 2), "status": ("in", OPEN_STATES)},
			pluck="employee",
		)
	)
	fields = ["name", "employee_name", "designation", "department", "company"]
	if frappe.get_meta("Employee").has_field("nationality"):
		fields.append("nationality")
	employees = frappe.get_all("Employee", filters=filters, fields=fields, order_by="employee_name asc")
	return [e for e in employees if e.name not in covered]


@frappe.whitelist()
def create_contracts(employees: list[str] | str) -> dict:
	"""Create draft contracts. Large batches run in the background and notify the user when done."""
	frappe.has_permission("Employee Contract", "create", throw=True)
	if isinstance(employees, str):
		employees = frappe.parse_json(employees)
	employees = list(dict.fromkeys(employees))

	if len(employees) > BULK_SYNC_LIMIT:
		frappe.enqueue(
			_create_contracts,
			employees=employees,
			notify_user=frappe.session.user,
			queue="long",
			timeout=1800,
		)
		return {"queued": True, "count": len(employees)}

	return _create_contracts(employees)


def _create_contracts(employees: list[str], notify_user: str | None = None) -> dict:
	created, failed = [], []
	for employee in employees:
		savepoint = f"hrd_contract_{len(created) + len(failed)}"
		frappe.db.savepoint(savepoint)
		try:
			doc = build_contract(employee)
			doc.insert()
			created.append(doc.name)
		except Exception as e:
			frappe.db.rollback(save_point=savepoint)
			message = frappe.utils.strip_html(str(e)) or e.__class__.__name__
			failed.append({"employee": employee, "error": message})

	frappe.clear_messages()
	result = {"queued": False, "created": created, "failed": failed}

	if notify_user:
		frappe.publish_realtime("hr_documents_contracts_created", result, user=notify_user)
		frappe.get_doc(
			{
				"doctype": "Notification Log",
				"for_user": notify_user,
				"type": "Alert",
				"document_type": "Employee Contract",
				"subject": _("Contract generation finished: {0} created, {1} failed").format(
					len(created), len(failed)
				),
			}
		).insert(ignore_permissions=True)
	return result
