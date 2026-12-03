# Copyright (c) 2026, Ahmed Shafeez and contributors
# For license information, please see license.txt

import frappe
from frappe.model.workflow import apply_workflow
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, add_years, getdate, today

from hrms.hr_documents.doctype.employee_contract.test_employee_contract import (
	COMPANY,
	employee,
	setup_company,
)
from hrms.hr_documents.report.policy_acknowledgement_compliance import (
	policy_acknowledgement_compliance as report,
)
from hrms.hr_documents.policies import acknowledgement, portal
from hrms.hr_documents.setup.policy_pack import POLICIES


def department(name: str) -> str:
	full = frappe.db.get_value("Department", {"department_name": name, "company": COMPANY})
	if full:
		return full
	return (
		frappe.get_doc(
			{
				"doctype": "Department",
				"department_name": name,
				"company": COMPANY,
				"parent_department": "All Departments",
			}
		)
		.insert()
		.name
	)


def employee_with_user(email: str, **kwargs) -> str:
	if not frappe.db.exists("User", email):
		frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": email.split("@")[0],
				"send_welcome_email": 0,
				"roles": [{"role": "Employee"}],
			}
		).insert()
	name = employee(email, **kwargs)
	frappe.db.set_value("Employee", name, "user_id", email)
	return name


def policy(code: str):
	return frappe.get_doc("HR Policy", {"company": COMPANY, "policy_code": code})


def publish(doc):
	# Tests in a class share one transaction, so an earlier test may already have published it.
	if doc.status == "Published":
		return doc
	for action in ("Submit for Review", "Approve", "Approve"):
		doc = apply_workflow(doc, action)
	return frappe.get_doc("HR Policy", doc.name)


def acks(doc, **filters):
	return frappe.get_all(
		"Document Acknowledgement",
		filters={"document_type": "HR Policy", "document_name": doc.name, **filters},
		fields=["name", "employee", "status", "round", "reason"],
	)


class TestHRPolicy(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		setup_company()
		frappe.db.set_value("Workflow", "HR Policy Approval", "send_email_alert", 0)
		frappe.clear_document_cache("Workflow", "HR Policy Approval")
		self.staff = employee_with_user("hrd-pol-a@example.com")

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_starter_pack_installed_as_draft(self):
		codes = frappe.get_all("HR Policy", filters={"company": COMPANY}, pluck="policy_code")
		self.assertEqual(set(codes) >= {p["code"] for p in POLICIES}, True)
		self.assertEqual(len(POLICIES), 28)
		self.assertEqual(policy("ISP-01").status, "Draft")
		self.assertTrue(policy("ISP-04").iso_controls)
		# Targeted policies need HR to choose who they apply to before publishing.
		self.assertFalse(policy("ISP-13").applies_to)

	def test_publish_starts_round_for_everyone(self):
		doc = publish(policy("ISP-02"))
		self.assertEqual(doc.status, "Published")
		self.assertEqual(doc.version, 1)
		self.assertEqual(doc.current_round, "v1")
		active = frappe.db.count("Employee", {"company": COMPANY, "status": "Active"})
		self.assertEqual(len(acks(doc, round="v1")), active)
		self.assertEqual(getdate(doc.next_review_date), getdate(add_years(today(), 1)))

	def test_targeted_policy_needs_applies_to(self):
		doc = policy("ISP-13")
		doc = apply_workflow(doc, "Submit for Review")
		doc = apply_workflow(doc, "Approve")
		self.assertRaises(frappe.ValidationError, apply_workflow, doc, "Approve")

	def test_published_text_is_locked(self):
		doc = publish(policy("ISP-03"))
		doc.body += "<p>Changed</p>"
		self.assertRaises(frappe.ValidationError, doc.save)

	def test_new_version_supersedes_open_acknowledgements(self):
		doc = publish(policy("ISP-07"))
		doc = apply_workflow(doc, "Start Review")
		doc = frappe.get_doc("HR Policy", doc.name)
		doc.body += "<p>Printers must be cleared every hour.</p>"
		doc.save()
		doc = publish(doc)
		self.assertEqual(doc.version, 2)
		self.assertEqual(doc.current_round, "v2")
		self.assertFalse(acks(doc, round="v1", status=("in", ("Pending", "Overdue"))))
		self.assertTrue(acks(doc, round="v2", status="Pending"))

	def test_confirm_unchanged_keeps_version(self):
		doc = publish(policy("ISP-09"))
		doc = apply_workflow(doc, "Start Review")
		doc = apply_workflow(doc, "Confirm Unchanged")
		doc = frappe.get_doc("HR Policy", doc.name)
		self.assertEqual(doc.version, 1)
		self.assertEqual(doc.current_round, "v1")

	def test_department_policy_follows_employee_moves(self):
		kitchen, spa = department("HRD Kitchen"), department("HRD Spa")
		cook = employee("hrd-pol-cook@example.com", department=kitchen)
		doc = policy("ISP-14")
		doc.append("applies_to", {"applies_to": "Department", "department": spa})
		doc.save()
		doc = publish(doc)
		self.assertNotIn(cook, [a.employee for a in acks(doc)])

		emp = frappe.get_doc("Employee", cook)
		emp.department = spa
		emp.save()
		self.assertIn(cook, [a.employee for a in acks(doc, status="Pending")])

	def test_only_the_employee_can_acknowledge(self):
		other = employee_with_user("hrd-pol-b@example.com")
		doc = publish(policy("HRP-01"))
		mine = next(a for a in acks(doc) if a.employee == self.staff)
		theirs = next(a for a in acks(doc) if a.employee == other)

		frappe.set_user("hrd-pol-a@example.com")
		self.assertRaises(frappe.PermissionError, portal.acknowledge, theirs.name)
		portal.acknowledge(mine.name)
		frappe.set_user("Administrator")
		row = frappe.get_doc("Document Acknowledgement", mine.name)
		self.assertEqual(row.status, "Acknowledged")
		self.assertEqual(row.method, "Portal")

	def test_user_linked_after_acknowledgement_was_created(self):
		doc = publish(policy("HRP-03"))
		late = employee("hrd-pol-late@example.com")  # created without a user account
		row = next(a for a in acks(doc) if a.employee == late)
		frappe.get_doc(
			{
				"doctype": "User",
				"email": "hrd-pol-late@example.com",
				"first_name": "Late",
				"send_welcome_email": 0,
			}
		).insert()
		emp = frappe.get_doc("Employee", late)
		emp.user_id = "hrd-pol-late@example.com"
		emp.save()
		self.assertEqual(
			frappe.db.get_value("Document Acknowledgement", row.name, "user"), "hrd-pol-late@example.com"
		)
		frappe.set_user("hrd-pol-late@example.com")
		portal.acknowledge(row.name)
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value("Document Acknowledgement", row.name, "status"), "Acknowledged")

	def test_overdue_and_annual_round(self):
		doc = publish(policy("HRP-05"))
		row = next(a for a in acks(doc) if a.employee == self.staff)
		frappe.db.set_value("Document Acknowledgement", row.name, "due_date", add_days(today(), -1))
		acknowledgement.mark_overdue()
		self.assertEqual(frappe.db.get_value("Document Acknowledgement", row.name, "status"), "Overdue")

		frappe.db.set_value("HR Policy", doc.name, "round_started_on", add_years(today(), -1))
		frappe.db.set_value("HR Document Settings", COMPANY, "annual_ack_month", "January")
		acknowledgement.start_annual_rounds()
		year = str(getdate(today()).year)
		self.assertEqual(frappe.db.get_value("HR Policy", doc.name, "current_round"), year)
		self.assertEqual(frappe.db.get_value("Document Acknowledgement", row.name, "status"), "Superseded")
		self.assertTrue(acks(doc, round=year, employee=self.staff))

	def test_portal_shows_only_my_documents(self):
		published = publish(policy("ISP-02"))
		spa = department("HRD Spa")
		targeted = policy("ISP-16")
		targeted.append("applies_to", {"applies_to": "Department", "department": spa})
		targeted.save()
		targeted = publish(targeted)

		frappe.set_user("hrd-pol-a@example.com")
		mine = portal.get_my_documents()
		names = [p["name"] for p in mine["policies"]]
		self.assertIn(published.name, names)
		self.assertNotIn(targeted.name, names)
		self.assertTrue(portal.get_policy(published.name)["body"])
		self.assertRaises(frappe.PermissionError, portal.get_policy, targeted.name)

	def test_compliance_report(self):
		doc = publish(policy("ISP-11"))
		frappe.set_user("hrd-pol-a@example.com")
		portal.acknowledge(next(a.name for a in acks(doc) if a.employee == self.staff))
		frappe.set_user("Administrator")

		_columns, rows, _msg, _chart, summary = report.execute({"company": COMPANY, "policy": doc.name})
		self.assertEqual(len(rows), 1)
		self.assertEqual(rows[0]["acknowledged"], 1)
		self.assertEqual(rows[0]["required"], len(acks(doc, round="v1")))
		self.assertTrue(summary)
