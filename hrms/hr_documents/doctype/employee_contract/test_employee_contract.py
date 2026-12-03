# Copyright (c) 2026, Ahmed Shafeez and contributors
# For license information, please see license.txt

import frappe
from frappe.model.workflow import apply_workflow
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, add_months, getdate, today

from hrms.hr_documents.contracts.files import build_docx
from hrms.hr_documents.contracts.generator import (
	_create_contracts,
	build_contract,
	get_employees_without_contract,
)
from hrms.hr_documents.contracts.render import render_contract_html
from hrms.hr_documents.doctype.employee_contract.employee_contract import make_renewal

COMPANY = "_Test Company"
DESIGNATION = "HRD Test Officer"


def setup_company():
	if not frappe.db.exists("Designation", DESIGNATION):
		frappe.get_doc({"doctype": "Designation", "designation_name": DESIGNATION}).insert()
	if not frappe.db.exists("HR Document Settings", COMPANY):
		frappe.get_doc(
			{
				"doctype": "HR Document Settings",
				"company": COMPANY,
				"default_jurisdiction": "Maldives",
				"default_notice_period_days": 30,
				"category_map": [{"employment_type": "Intern", "contract_category": "Permanent"}],
			}
		).insert()
	for name in frappe.get_all("Contract Template", filters={"jurisdiction": "Maldives"}, pluck="name"):
		frappe.db.set_value("Contract Template", name, "status", "Published")
	frappe.clear_cache(doctype="Contract Template")
	# In tests Frappe sends workflow emails synchronously and renders the print on the same doc object,
	# which leaves doc.flags.in_print set and turns later saves into no-ops.
	frappe.db.set_value("Workflow", "Employee Contract Approval", "send_email_alert", 0)
	frappe.clear_document_cache("Workflow", "Employee Contract Approval")


def employee(email: str, nationality: str = "Maldives", company: str = COMPANY, **kwargs) -> str:
	if name := frappe.db.get_value("Employee", {"company_email": email}):
		return name
	foreign = nationality != "Maldives"
	doc = frappe.get_doc(
		{
			"doctype": "Employee",
			"naming_series": "EMP-",
			"first_name": email.split("@")[0],
			"company": company,
			"company_email": email,
			"date_of_birth": "1990-05-08",
			"date_of_joining": "2024-01-01",
			"gender": "Female",
			"status": "Active",
			"employment_type": "Intern",
			"designation": DESIGNATION,
			"nationality": nationality,
			"passport_number": "P1234567" if foreign else None,
			"work_permit_number": "WP-9988" if foreign else None,
			"work_permit_expiry_date": add_months(today(), 18) if foreign else None,
			**kwargs,
		}
	).insert()
	return doc.name


def contract(employee_name: str, **values):
	doc = build_contract(employee_name)
	doc.update(values)
	if "contract_category" in values or "residency" in values:
		doc.contract_template = frappe.db.get_value(
			"Contract Template",
			{"residency": doc.residency, "contract_category": doc.contract_category, "status": "Published"},
		)
	return doc


class TestEmployeeContract(IntegrationTestCase):
	def setUp(self):
		setup_company()
		frappe.set_user("Administrator")

	def test_local_employee_gets_local_permanent_template(self):
		doc = build_contract(employee("hrd-local@example.com"))
		self.assertEqual(doc.residency, "Local")
		self.assertEqual(doc.contract_category, "Permanent")
		self.assertEqual(doc.contract_template, "MV-LOC-PER")
		self.assertFalse(doc.end_date)
		doc.insert()
		self.assertEqual(doc.status, "Draft")
		self.assertFalse(doc.requires_director_approval)

	def test_foreign_employee_needs_director_approval(self):
		doc = build_contract(employee("hrd-foreign@example.com", nationality="Thailand"))
		self.assertEqual(doc.residency, "Foreign")
		self.assertEqual(doc.contract_template, "MV-FOR-PER")
		self.assertEqual(doc.work_permit_no, "WP-9988")
		doc.insert()
		self.assertTrue(doc.requires_director_approval)

	def test_salary_above_threshold_needs_director_approval(self):
		frappe.db.set_value("HR Document Settings", COMPANY, "director_approval_salary_threshold", 20000)
		doc = contract(employee("hrd-rich@example.com"), basic_salary=25000)
		doc.insert()
		self.assertTrue(doc.requires_director_approval)
		frappe.db.set_value("HR Document Settings", COMPANY, "director_approval_salary_threshold", 0)

	def test_temporary_contract_is_three_months_at_most(self):
		emp = employee("hrd-temp@example.com")
		start = getdate("2026-01-01")
		ok = contract(emp, contract_category="Temporary", start_date=start, end_date="2026-03-31")
		ok.validate()

		too_long = contract(emp, contract_category="Temporary", start_date=start, end_date="2026-04-01")
		self.assertRaises(frappe.ValidationError, too_long.validate)

	def test_fixed_term_must_be_longer_than_three_months(self):
		emp = employee("hrd-fixed@example.com")
		short = contract(emp, contract_category="Fixed-term", start_date="2026-01-01", end_date="2026-03-31")
		self.assertRaises(frappe.ValidationError, short.validate)
		ok = contract(emp, contract_category="Fixed-term", start_date="2026-01-01", end_date="2026-12-31")
		ok.validate()

	def test_permanent_contract_cannot_have_end_date(self):
		doc = contract(employee("hrd-perm@example.com"), end_date="2027-01-01")
		self.assertRaises(frappe.ValidationError, doc.validate)

	def test_probation_capped_by_jurisdiction(self):
		emp = employee("hrd-prob@example.com")
		doc = contract(emp, start_date="2026-01-01", has_probation=1, probation_months=4)
		self.assertRaises(frappe.ValidationError, doc.validate)

		doc = contract(emp, start_date="2026-01-01", has_probation=1, probation_months=3)
		doc.validate()
		self.assertEqual(getdate(doc.probation_end_date), getdate("2026-03-31"))

	def test_foreign_details_required_after_draft(self):
		emp = employee("hrd-nopermit@example.com", nationality="Nepal", work_permit_number=None)
		doc = build_contract(emp)
		doc.insert()  # drafts may be incomplete
		doc.status = "HR Review"
		self.assertRaises(frappe.ValidationError, doc.save)

	def test_only_one_open_contract_per_employee(self):
		emp = employee("hrd-dup@example.com")
		build_contract(emp).insert()
		self.assertRaises(frappe.ValidationError, build_contract(emp).insert)

	def test_rendering_picks_clauses_by_residency_and_condition(self):
		local = contract(employee("hrd-render-l@example.com"), has_probation=1, probation_months=2)
		local.validate()
		html = render_contract_html(local)
		self.assertIn("Pension", html)
		self.assertIn("Probation", html)
		self.assertNotIn("Work Permit and Visa", html)
		self.assertIn(local.employee_name, html)

		foreign = build_contract(employee("hrd-render-f@example.com", nationality="Sri Lanka"))
		foreign.has_probation = 0
		foreign.validate()
		html = render_contract_html(foreign)
		self.assertIn("Work Permit and Visa", html)
		self.assertIn("WP-9988", html)
		self.assertNotIn("Pension", html)
		self.assertNotIn("1. Probation", html)

	def test_workflow_to_active_and_renewal_supersedes(self):
		emp = employee("hrd-flow@example.com")
		doc = contract(
			emp,
			contract_category="Fixed-term",
			start_date=add_days(today(), -30),
			end_date=add_months(today(), 6),
			has_probation=0,
		)
		doc.insert()

		for action in ("Submit for Review", "Approve", "Approve"):
			doc = apply_workflow(doc, action)
		self.assertEqual(doc.status, "Approved")
		self.assertEqual(doc.docstatus, 1)
		self.assertIn(doc.employee_name, doc.contract_body)
		self.assertTrue(frappe.db.get_value("Employee Contract", doc.name, "docx_file"))

		doc.signed_file = "/private/files/signed.pdf"
		doc.save()
		doc = apply_workflow(doc, "Mark Signed")
		doc.reload()
		self.assertEqual(doc.status, "Active")
		self.assertEqual(
			getdate(frappe.db.get_value("Employee", emp, "contract_end_date")), getdate(doc.end_date)
		)

		renewal = frappe.get_doc("Employee Contract", make_renewal(doc.name))
		self.assertEqual(renewal.contract_type, "Renewal")
		self.assertEqual(getdate(renewal.start_date), getdate(add_days(doc.end_date, 1)))
		renewal.activate()
		self.assertEqual(frappe.db.get_value("Employee Contract", doc.name, "status"), "Superseded")
		self.assertEqual(frappe.db.get_value("Employee Contract", doc.name, "superseded_by"), renewal.name)

	def test_bulk_generation_reports_failures(self):
		ok = employee("hrd-bulk-ok@example.com")
		other_company = frappe.db.get_value("Company", {"name": ("!=", COMPANY)})
		missing = [e.name for e in get_employees_without_contract(company=COMPANY)]
		self.assertIn(ok, missing)

		targets = [ok]
		if other_company:
			targets.append(employee("hrd-bulk-bad@example.com", company=other_company))
		result = _create_contracts(targets)
		self.assertEqual(len(result["created"]), 1)
		if other_company:
			self.assertEqual(len(result["failed"]), 1)
		self.assertNotIn(ok, [e.name for e in get_employees_without_contract(company=COMPANY)])

	def test_word_export(self):
		doc = build_contract(employee("hrd-docx@example.com"))
		doc.contract_body = render_contract_html(doc)
		content = build_docx(doc)
		self.assertTrue(content.startswith(b"PK"))
