"""Starter pack for the Maldives: jurisdiction defaults, clause library and six contract templates.

Values follow the Employment Act (Law No. 2/2008) and the Pension Act (Law No. 8/2009) as generally
understood. They are starting defaults only, are not verified against current amendments, and every
template must be reviewed by a qualified Maldivian employment lawyer before it is published for use.
"""

JURISDICTION = {
	"jurisdiction_name": "Maldives",
	"country": "Maldives",
	"law_name": "Employment Act (Law No. 2/2008)",
	"temporary_max_months": 3,
	"fixed_term_max_months": 24,
	"probation_max_months": 3,
	"max_weekly_hours": 48,
	"ramadan_weekly_hours": 36,
	"work_days_per_week": 6,
	"overtime_rate": 1.25,
	"holiday_overtime_rate": 1.5,
	"pension_employee_percent": 7,
	"pension_employer_percent": 7,
	"annual_leave_days": 30,
	"sick_leave_days": 30,
	"family_leave_days": 10,
	"maternity_leave_days": 60,
	"paternity_leave_days": 3,
	"notice_rules": [
		{"min_service_months": 0, "notice_days": 30, "note": "Default, confirm against the Act"},
	],
	"source_notes": (
		"<p><strong>Unverified starting defaults.</strong> Each value comes from general knowledge of the "
		"Employment Act (Law No. 2/2008) and the Pension Act (Law No. 8/2009). Confirm every value against "
		"current law and amendments (especially maternity and paternity leave, notice periods, minimum wage "
		"and rules for foreign employees), record the source here, then set Last Verified On.</p>"
	),
}

# Templates are installed as Draft. HR publishes each one after legal review; drafts cannot be used.

# (code, title, residency, condition, body)
CLAUSES = [
	(
		"MV-PARTIES",
		"Parties",
		"Both",
		"",
		"""<p>This contract of employment is made on {{ date(doc.start_date) }} between:</p>
<ol>
<li><strong>{{ company.company_name }}</strong>, a company registered in {{ company.country }}{% if company.tax_id %} (registration {{ company.tax_id }}){% endif %} (the "Employer"); and</li>
<li><strong>{{ doc.employee_name }}</strong>{% if doc.residency == "Foreign" %}, holder of passport number {{ doc.passport_no or "____________" }}{% else %}{% if employee.get("national_id") %}, ID card number {{ employee.national_id }}{% endif %}{% endif %} (the "Employee").</li>
</ol>""",
	),
	(
		"MV-POSITION",
		"Position and Duties",
		"Both",
		"",
		"""<p>The Employer employs the Employee as <strong>{{ doc.designation }}</strong>{% if department_name %} in the {{ department_name }} department{% endif %}{% if doc.reports_to_name %}, reporting to {{ doc.reports_to_name }}{% endif %}.</p>
<p>The Employee will perform the duties set out in the job description for this position as issued and updated by the Employer from time to time, and any other reasonable duties consistent with the position.</p>""",
	),
	(
		"MV-TERM-TEMPORARY",
		"Term (Temporary Employment)",
		"Both",
		"doc.contract_category == 'Temporary'",
		"""<p>This is a temporary contract. Employment starts on <strong>{{ date(doc.start_date) }}</strong> and ends on <strong>{{ date(doc.end_date) }}</strong>, a period of no more than {{ jurisdiction.temporary_max_months }} months.</p>
<p>The contract ends automatically on the end date unless the parties agree in writing to extend it or to enter into a new contract.</p>""",
	),
	(
		"MV-TERM-FIXED",
		"Term (Fixed-term Employment)",
		"Both",
		"doc.contract_category == 'Fixed-term'",
		"""<p>This is a fixed-term contract. Employment starts on <strong>{{ date(doc.start_date) }}</strong> and ends on <strong>{{ date(doc.end_date) }}</strong>.</p>
<p>The contract ends automatically on the end date unless renewed in writing before that date. Any renewal is subject to the {{ jurisdiction.law_name }}.</p>""",
	),
	(
		"MV-TERM-PERMANENT",
		"Term (Permanent Employment)",
		"Both",
		"doc.contract_category == 'Permanent'",
		"""<p>Employment starts on <strong>{{ date(doc.start_date) }}</strong> and continues until ended in accordance with this contract and the {{ jurisdiction.law_name }}.</p>""",
	),
	(
		"MV-PROBATION",
		"Probation",
		"Both",
		"doc.has_probation",
		"""<p>The first {{ doc.probation_months }} month{% if doc.probation_months != 1 %}s{% endif %} of employment, ending on {{ date(doc.probation_end_date) }}, is a probationary period. During probation the Employer will assess the Employee's suitability for the position.</p>
<p>During probation either party may end the employment as permitted by the {{ jurisdiction.law_name }}. On successful completion the Employer will confirm the employment in writing.</p>""",
	),
	(
		"MV-PLACE",
		"Place of Work",
		"Both",
		"",
		"""<p>The Employee's place of work is <strong>{{ doc.work_location }}</strong>. The Employer may require the Employee to work at other locations in {{ jurisdiction.country }} where the business reasonably requires it.</p>""",
	),
	(
		"MV-HOURS",
		"Working Hours",
		"Both",
		"",
		"""<p>Normal working hours are {{ doc.working_hours_per_week | int }} hours a week over {{ doc.work_days_per_week }} days, arranged by the Employer in shifts or rosters as the business requires, and will not exceed the limits set by the {{ jurisdiction.law_name }}.</p>
<p>During the month of Ramadan, working hours for Muslim employees will not exceed {{ jurisdiction.ramadan_weekly_hours | int }} hours a week.</p>""",
	),
	(
		"MV-PAY",
		"Remuneration",
		"Both",
		"",
		"""<p>The Employer will pay the Employee a basic salary of <strong>{{ money(doc.basic_salary) }}</strong> ({{ words(doc.basic_salary) }}) per {{ {"Monthly": "month", "Fortnightly": "fortnight", "Weekly": "week"}[doc.payment_frequency] }}.</p>
{% if doc.allowances %}<p>In addition, the Employee will receive:</p>
<ul>{% for a in doc.allowances %}<li>{{ a.allowance }}: {{ money(a.amount) }} {{ {"Monthly": "per month", "Annually": "per year", "One-off": "once"}[a.frequency] }}</li>{% endfor %}</ul>{% endif %}
<p>Salary is paid {{ doc.payment_frequency | lower }} in arrears into a bank account nominated by the Employee. The Employer will deduct income tax and any other amounts required by law.</p>""",
	),
	(
		"MV-OVERTIME",
		"Overtime",
		"Both",
		"doc.overtime_applicable",
		"""<p>Work beyond normal working hours must be approved in advance by the Employer. Approved overtime is paid at {{ jurisdiction.overtime_rate }} times the normal hourly rate, and at {{ jurisdiction.holiday_overtime_rate }} times the normal hourly rate on Fridays and public holidays, or as otherwise required by the {{ jurisdiction.law_name }}.</p>""",
	),
	(
		"MV-SERVICE-CHARGE",
		"Service Charge",
		"Both",
		"doc.service_charge_applicable",
		"""<p>The Employee is entitled to a share of the service charge collected by the Employer, distributed in accordance with the applicable law and the Employer's service charge policy.</p>""",
	),
	(
		"MV-PENSION",
		"Pension",
		"Local",
		"",
		"""<p>The Employer will register the Employee with the Maldives Retirement Pension Scheme. The Employee will contribute {{ jurisdiction.pension_employee_percent | int }}% and the Employer {{ jurisdiction.pension_employer_percent | int }}% of pensionable wage each month, or such other rates as the law requires.</p>""",
	),
	(
		"MV-LEAVE",
		"Leave",
		"Both",
		"",
		"""<p>The Employee is entitled to the following paid leave, subject to the {{ jurisdiction.law_name }}{% if doc.contract_category == "Temporary" %} and pro-rated where the law allows{% endif %}:</p>
<ul>
<li>Annual leave: {{ doc.annual_leave_days }} days after each 12 months of continuous service.</li>
<li>Sick leave: up to {{ jurisdiction.sick_leave_days }} days a year, supported by a medical certificate where required.</li>
<li>Family responsibility leave: up to {{ jurisdiction.family_leave_days }} days a year.</li>
<li>Maternity leave: {{ jurisdiction.maternity_leave_days }} days; paternity leave: {{ jurisdiction.paternity_leave_days }} days.</li>
<li>Public holidays declared by the Government of Maldives.</li>
</ul>
<p>Leave is requested and approved through the Employer's leave system.</p>""",
	),
	(
		"MV-WORK-PERMIT",
		"Work Permit and Visa",
		"Foreign",
		"",
		"""<p>This employment depends on the Employee holding a valid work permit and visa for the Maldives. Work permit number: <strong>{{ doc.work_permit_no or "____________" }}</strong>{% if doc.work_permit_expiry %}, valid until {{ date(doc.work_permit_expiry) }}{% endif %}.{% if doc.visa_no %} Visa number: {{ doc.visa_no }}{% if doc.visa_expiry %}, valid until {{ date(doc.visa_expiry) }}{% endif %}.{% endif %}</p>
<p>The Employer will apply for and renew the work permit and visa and pay the related government fees. The Employee will provide documents and attend appointments as required. If a permit cannot lawfully be obtained or renewed, this contract may end in accordance with the law.</p>""",
	),
	(
		"MV-ACCOMMODATION",
		"Accommodation and Food",
		"Foreign",
		"",
		"""{% if doc.accommodation == "Provided" %}<p>The Employer will provide the Employee with accommodation that meets the standards set by Maldivian regulations, free of charge.</p>{% elif doc.accommodation == "Allowance" %}<p>The Employer will pay an accommodation allowance of {{ money(doc.accommodation_allowance) }} per month.</p>{% else %}<p>The Employee will arrange their own accommodation.</p>{% endif %}
{% if doc.food_provided %}<p>The Employer will provide meals while the Employee is on duty.</p>{% elif doc.food_allowance %}<p>The Employer will pay a food allowance of {{ money(doc.food_allowance) }} per month.</p>{% endif %}""",
	),
	(
		"MV-RETURN-TICKET",
		"Travel",
		"Foreign",
		"doc.return_ticket != 'None'",
		"""<p>The Employer will provide a return air ticket ({{ doc.return_ticket_class or "Economy" }} class) between the Maldives and the Employee's home country {% if doc.return_ticket == "Annually" %}once every year of service{% elif doc.return_ticket == "Every 2 Years" %}once every two years of service{% else %}at the end of this contract{% endif %}, and a one-way ticket home when the employment ends, unless the Employee is dismissed for serious misconduct where the law allows otherwise.</p>""",
	),
	(
		"MV-INSURANCE",
		"Medical Insurance",
		"Foreign",
		"",
		"""<p>The Employer will provide medical insurance for the Employee for the duration of employment{% if doc.medical_insurance_provider %} through {{ doc.medical_insurance_provider }}{% endif %}{% if doc.medical_insurance_cover %}, with cover of up to {{ money(doc.medical_insurance_cover) }} a year{% endif %}, as required by Maldivian law for foreign employees.</p>""",
	),
	(
		"MV-DEPOSIT",
		"Deposit",
		"Foreign",
		"doc.deposit_amount",
		"""{% if doc.deposit_paid_by == "Employer" %}<p>The Employer has paid the deposit required by the authorities for employing a foreign worker ({{ money(doc.deposit_amount) }}). This deposit is the Employer's cost and will not be deducted from the Employee's salary.</p>{% else %}<p>The Employee will pay a deposit of {{ money(doc.deposit_amount) }}, which will be refunded in full when the employment ends, less only amounts the law allows to be deducted.</p>{% endif %}""",
	),
	(
		"MV-CONFIDENTIALITY",
		"Confidentiality",
		"Both",
		"",
		"""<p>The Employee must keep confidential all information about the Employer, its clients, suppliers and staff that is not public, both during and after employment. The Employee may use such information only to perform their duties and must not disclose it to anyone without authorisation, except where required by law.</p>""",
	),
	(
		"MV-POLICIES",
		"Company Policies and Information Security",
		"Both",
		"",
		"""<p>The Employee must follow the Employer's policies as issued and updated from time to time, including the code of conduct, acceptable use, information security and data protection policies. The Employee will acknowledge these policies when asked and complete any required training.</p>""",
	),
	(
		"MV-IP",
		"Intellectual Property",
		"Both",
		"",
		"""<p>Everything the Employee creates in the course of employment, including documents, designs, software and processes, belongs to the Employer. The Employee will sign any documents reasonably needed to confirm this.</p>""",
	),
	(
		"MV-CONDUCT",
		"Conduct and Discipline",
		"Both",
		"",
		"""<p>The Employee must act honestly and professionally and follow lawful instructions. Disciplinary matters are handled under the Employer's disciplinary procedure and the {{ jurisdiction.law_name }}.</p>""",
	),
	(
		"MV-TERMINATION",
		"Ending the Contract",
		"Both",
		"",
		"""<p>After any probationary period, either party may end this contract by giving {{ doc.notice_period_days }} days' written notice, or longer where the {{ jurisdiction.law_name }} requires it. The Employer may pay salary in place of notice.</p>
<p>The Employer may end the contract without notice for serious misconduct as permitted by the law. Any dispute may be referred to the Employment Tribunal.</p>""",
	),
	(
		"MV-RETURN-PROPERTY",
		"Return of Property",
		"Both",
		"",
		"""<p>When employment ends, the Employee must return all property of the Employer, including equipment, documents, access cards and data, and must not keep copies.</p>""",
	),
	(
		"MV-SPECIAL",
		"Special Terms",
		"Both",
		"doc.special_terms",
		"""{{ doc.special_terms }}""",
	),
	(
		"MV-LAW",
		"Governing Law",
		"Both",
		"",
		"""<p>This contract is governed by the laws of the Maldives. Matters not covered by this contract are governed by the {{ jurisdiction.law_name }} and its regulations. If any term is less favourable to the Employee than the law allows, the law applies instead.</p>""",
	),
]

COMMON_START = ["MV-PARTIES", "MV-POSITION"]
TERM = {
	"Temporary": "MV-TERM-TEMPORARY",
	"Fixed-term": "MV-TERM-FIXED",
	"Permanent": "MV-TERM-PERMANENT",
}
COMMON_MIDDLE = ["MV-PROBATION", "MV-PLACE", "MV-HOURS", "MV-PAY", "MV-OVERTIME", "MV-SERVICE-CHARGE"]
LOCAL_ONLY = ["MV-PENSION"]
FOREIGN_ONLY = ["MV-WORK-PERMIT", "MV-ACCOMMODATION", "MV-RETURN-TICKET", "MV-INSURANCE", "MV-DEPOSIT"]
COMMON_END = [
	"MV-LEAVE",
	"MV-CONFIDENTIALITY",
	"MV-POLICIES",
	"MV-IP",
	"MV-CONDUCT",
	"MV-TERMINATION",
	"MV-RETURN-PROPERTY",
	"MV-SPECIAL",
	"MV-LAW",
]

CODES = {"Local": "LOC", "Foreign": "FOR"}
CATEGORY_CODES = {"Temporary": "TMP", "Fixed-term": "FIX", "Permanent": "PER"}

PREAMBLE = ""
CLOSING = (
	"<p>This contract, together with the job description and the Employer's policies referred to in it, is "
	"the whole agreement between the parties and replaces any earlier agreement about the employment. "
	"Changes are valid only if made in writing and signed by both parties.</p>"
)


def templates() -> list[dict]:
	result = []
	for residency in ("Local", "Foreign"):
		for category in ("Temporary", "Fixed-term", "Permanent"):
			clauses = (
				COMMON_START
				+ [TERM[category]]
				+ COMMON_MIDDLE
				+ (LOCAL_ONLY if residency == "Local" else FOREIGN_ONLY)
				+ COMMON_END
			)
			result.append(
				{
					"template_name": f"MV-{CODES[residency]}-{CATEGORY_CODES[category]}",
					"jurisdiction": "Maldives",
					"residency": residency,
					"contract_category": category,
					"document_title": f"Contract of Employment ({category})",
					"preamble": PREAMBLE,
					"closing": CLOSING,
					"clauses": [{"clause": code} for code in clauses],
				}
			)
	return result
