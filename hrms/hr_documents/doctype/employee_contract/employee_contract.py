# Copyright (c) 2026, Ahmed Shafeez and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_days, add_months, cint, flt, getdate, today

from hrms.hr_documents.contracts.render import render_contract_html
from hrms.hr_documents.job_descriptions.acknowledgement import current_job_description

DRAFT_STATES = ("Draft",)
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
CLOSED_STATES = ("Expired", "Superseded", "Terminated", "Cancelled")

FREQUENCY_TO_MONTHLY = {"Monthly": 1, "Fortnightly": 26 / 12, "Weekly": 52 / 12}


class EmployeeContract(Document):
	def validate(self):
		self.set_defaults_from_template()
		self.validate_template()
		self.validate_dates()
		self.validate_probation()
		self.validate_single_open_contract()
		self.set_total_monthly_pay()
		self.set_requires_director_approval()
		self.validate_foreign_details()

	def before_submit(self):
		# Freeze the text: later changes to the employee or template never alter an approved contract.
		self.contract_body = render_contract_html(self)

	def on_submit(self):
		from hrms.hr_documents.contracts.files import queue_contract_files

		queue_contract_files(self.name)

	def on_update_after_submit(self):
		if self.status == "Signed" and not self.signed_on:
			self.db_set("signed_on", today())
		if self.status == "Signed" and getdate(self.start_date) <= getdate(today()):
			self.activate()
		if self.status == "Terminated" and not self.ended_on:
			self.db_set("ended_on", today())

	def on_cancel(self):
		self.db_set("status", "Cancelled")

	# ------------------------------------------------------------------ validation

	def set_defaults_from_template(self):
		if not self.contract_template:
			return
		template = frappe.get_cached_doc("Contract Template", self.contract_template)
		if not self.jurisdiction:
			self.jurisdiction = template.jurisdiction

	def validate_template(self):
		template = frappe.get_cached_doc("Contract Template", self.contract_template)
		if template.status != "Published":
			frappe.throw(_("Contract Template {0} is not published.").format(frappe.bold(template.name)))
		mismatched = [
			label
			for label, field in ((_("residency"), "residency"), (_("contract category"), "contract_category"))
			if template.get(field) != self.get(field)
		]
		if mismatched:
			frappe.throw(
				_("Contract Template {0} is for {1} / {2} contracts, but this contract is {3} / {4}.").format(
					frappe.bold(template.name),
					template.residency,
					template.contract_category,
					self.residency,
					self.contract_category,
				),
				title=_("Wrong Template"),
			)
		if template.company and template.company != self.company:
			frappe.throw(
				_("Contract Template {0} belongs to company {1}.").format(
					frappe.bold(template.name), template.company
				)
			)

	def get_jurisdiction(self):
		return frappe.get_cached_doc("Jurisdiction", self.jurisdiction)

	def validate_dates(self):
		start = getdate(self.start_date)
		rules = self.get_jurisdiction()
		# An amendment changes terms mid-contract, so length rules count from the original start.
		period_start = start
		if self.contract_type == "Amendment" and self.previous_contract:
			period_start = getdate(
				frappe.db.get_value("Employee Contract", self.previous_contract, "start_date")
			)

		if self.contract_category == "Permanent":
			if self.end_date:
				frappe.throw(_("A Permanent contract cannot have an end date."), title=_("Invalid Dates"))
			return

		if not self.end_date:
			frappe.throw(
				_("A {0} contract needs an end date.").format(self.contract_category),
				title=_("Invalid Dates"),
			)

		end = getdate(self.end_date)
		if end < start:
			frappe.throw(_("End Date cannot be before Start Date."), title=_("Invalid Dates"))

		temporary_months = cint(rules.temporary_max_months) or 3
		# The last day a Temporary contract may run, e.g. 1 Jan start -> 31 Mar for 3 months.
		temporary_limit = add_days(add_months(period_start, temporary_months), -1)

		if self.contract_category == "Temporary" and end > getdate(temporary_limit):
			frappe.throw(
				_(
					"A Temporary contract can run for at most {0} months (until {1}). Use Fixed-term instead."
				).format(temporary_months, frappe.format(temporary_limit, "Date")),
				title=_("Invalid Dates"),
			)

		if self.contract_category == "Fixed-term":
			if end <= getdate(temporary_limit):
				frappe.throw(
					_(
						"A Fixed-term contract must run for more than {0} months. Use Temporary instead."
					).format(temporary_months),
					title=_("Invalid Dates"),
				)
			fixed_max = cint(rules.fixed_term_max_months)
			if fixed_max and end > getdate(add_days(add_months(period_start, fixed_max), -1)):
				frappe.msgprint(
					_(
						"This Fixed-term contract runs longer than {0} months. Long or repeated fixed terms may be "
						"treated as permanent employment under {1}. Check before approving."
					).format(fixed_max, rules.law_name or rules.name),
					title=_("Long Fixed-term Contract"),
					indicator="orange",
				)

	def validate_probation(self):
		if not self.has_probation:
			self.probation_months = 0
			self.probation_end_date = None
			return

		limit = cint(self.get_jurisdiction().probation_max_months)
		if cint(self.probation_months) <= 0:
			frappe.throw(_("Enter the probation period in months."), title=_("Invalid Probation"))
		if limit and cint(self.probation_months) > limit:
			frappe.throw(
				_("Probation cannot be longer than {0} months under {1}.").format(limit, self.jurisdiction),
				title=_("Invalid Probation"),
			)

		self.probation_end_date = add_days(add_months(self.start_date, cint(self.probation_months)), -1)
		if self.end_date and getdate(self.probation_end_date) > getdate(self.end_date):
			frappe.throw(_("Probation cannot end after the contract ends."), title=_("Invalid Probation"))

	def validate_single_open_contract(self):
		"""One open contract per employee. Renewals and amendments may sit beside the contract they replace."""
		filters = {
			"employee": self.employee,
			"name": ("!=", self.name),
			"docstatus": ("<", 2),
			"status": ("in", OPEN_STATES),
		}
		if self.previous_contract:
			filters["name"] = ("not in", [self.name, self.previous_contract])

		existing = frappe.db.get_value("Employee Contract", filters, ["name", "status"], as_dict=True)
		if existing:
			hint = (
				_("Use Renew or Amend on that contract instead.")
				if existing.status in ("Active", "Signed")
				else _("Finish or cancel that one first.")
			)
			frappe.throw(
				_("{0} already has contract {1} ({2}). {3}").format(
					frappe.bold(self.employee_name or self.employee),
					frappe.get_desk_link("Employee Contract", existing.name),
					existing.status,
					hint,
				),
				title=_("Contract Exists"),
			)

	def set_total_monthly_pay(self):
		total = flt(self.basic_salary) * FREQUENCY_TO_MONTHLY.get(self.payment_frequency or "Monthly", 1)
		for row in self.allowances:
			if row.frequency == "Monthly":
				total += flt(row.amount)
			elif row.frequency == "Annually":
				total += flt(row.amount) / 12
		if self.residency == "Foreign":
			if self.accommodation == "Allowance":
				total += flt(self.accommodation_allowance)
			total += flt(self.food_allowance)
		self.total_monthly_pay = flt(total, self.precision("total_monthly_pay"))

	def set_requires_director_approval(self):
		threshold = flt(
			frappe.db.get_value("HR Document Settings", self.company, "director_approval_salary_threshold")
		)
		self.requires_director_approval = int(
			self.residency == "Foreign" or bool(threshold and flt(self.total_monthly_pay) > threshold)
		)

	def validate_foreign_details(self):
		if self.residency != "Foreign":
			return
		# Drafts may be incomplete (bulk-generated); details are needed before review.
		if self.status in DRAFT_STATES:
			return
		missing = [
			self.meta.get_label(field)
			for field in ("passport_no", "work_permit_no", "work_permit_expiry")
			if not self.get(field)
		]
		if missing:
			frappe.throw(
				_("Foreign employee contracts need: {0}").format(", ".join(missing)),
				title=_("Missing Foreign Employee Details"),
			)
		if (
			self.end_date
			and self.work_permit_expiry
			and getdate(self.end_date) > getdate(self.work_permit_expiry)
		):
			frappe.msgprint(
				_(
					"The contract ends after the work permit expires ({0}). Renew the permit or shorten the contract."
				).format(frappe.format(self.work_permit_expiry, "Date")),
				title=_("Work Permit Expires First"),
				indicator="orange",
			)

	# ------------------------------------------------------------------ lifecycle

	def activate(self):
		"""Make this the employee's Active contract and supersede the one it replaces."""
		others = frappe.get_all(
			"Employee Contract",
			filters={
				"employee": self.employee,
				"name": ("!=", self.name),
				"status": ("in", ("Active", "Signed")),
				"docstatus": 1,
			},
			pluck="name",
		)
		for name in others:
			frappe.db.set_value(
				"Employee Contract",
				name,
				{
					"status": "Superseded",
					"superseded_by": self.name,
					"ended_on": add_days(self.start_date, -1),
				},
			)
		self.db_set("status", "Active")
		self.update_employee()

	def update_employee(self):
		meta = frappe.get_meta("Employee")
		values = {"contract_end_date": self.end_date}
		if meta.has_field("contract_signed_date"):
			values["contract_signed_date"] = self.signed_on
		if meta.has_field("contract_type"):
			values["contract_type"] = self.contract_category
		frappe.db.set_value("Employee", self.employee, values)


# ---------------------------------------------------------------------- whitelisted


@frappe.whitelist()
def get_preview(name: str) -> str:
	doc = frappe.get_doc("Employee Contract", name)
	doc.check_permission("read")
	return doc.contract_body or render_contract_html(doc)


@frappe.whitelist()
def make_renewal(source_name: str) -> str:
	return _make_follow_up(source_name, "Renewal")


@frappe.whitelist()
def make_amendment(source_name: str) -> str:
	return _make_follow_up(source_name, "Amendment")


def _make_follow_up(source_name: str, contract_type: str) -> str:
	source = frappe.get_doc("Employee Contract", source_name)
	source.check_permission("read")
	frappe.has_permission("Employee Contract", "create", throw=True)
	if source.status not in ("Active", "Signed"):
		frappe.throw(_("Only an Active or Signed contract can be renewed or amended."))
	if contract_type == "Renewal" and source.contract_category == "Permanent":
		frappe.throw(_("A Permanent contract has no end date to renew. Use Amend to change its terms."))

	doc = frappe.copy_doc(source)
	doc.update(
		{
			"status": "Draft",
			"contract_type": contract_type,
			"previous_contract": source.name,
			"signed_file": None,
			"signed_on": None,
		}
	)
	if contract_type == "Renewal":
		# A renewal moves to the job description current now; an amendment keeps the signed version.
		doc.job_description = current_job_description(doc.company, doc.designation) or doc.job_description

	if contract_type == "Renewal" and source.end_date:
		length_days = (getdate(source.end_date) - getdate(source.start_date)).days
		doc.start_date = add_days(source.end_date, 1)
		doc.end_date = add_days(doc.start_date, length_days)
	elif contract_type == "Amendment":
		doc.start_date = max(getdate(today()), getdate(source.start_date))
	doc.has_probation = 0

	doc.insert()
	return doc.name
