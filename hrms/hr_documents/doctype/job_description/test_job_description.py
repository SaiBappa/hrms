# Copyright (c) 2026, Ahmed Shafeez and contributors
# For license information, please see license.txt

from unittest.mock import patch

import frappe
from frappe.model.workflow import apply_workflow
from frappe.tests import IntegrationTestCase

from hrms.hr_documents.ai import drafting
from hrms.hr_documents.contracts.generator import build_contract
from hrms.hr_documents.doctype.employee_contract.test_employee_contract import (
	COMPANY,
	employee,
	setup_company,
)
from hrms.hr_documents.doctype.hr_policy.test_hr_policy import employee_with_user
from hrms.hr_documents.doctype.job_description.job_description import make_new_version
from hrms.hr_documents.policies import portal

CHEF = "HRD Test Chef"
GRADE = "HRD Senior"

JD_DRAFT = {
	"purpose": "Runs the hot kitchen for the main restaurant.",
	"responsibilities": [
		{"area": "Service", "items": ["Run the pass during service", "Brief the brigade before service"]},
		{"area": "Food safety", "items": ["Keep HACCP records"]},
	],
	"kpis": ["Food cost under 30%"],
	"authority": ["Order stock up to USD 500"],
	"qualifications_required": ["Culinary diploma"],
	"qualifications_preferred": ["Resort experience"],
	"skills": ["Grill"],
	"competencies": ["Calm under pressure"],
	"working_conditions": ["Split shifts"],
	"infosec_responsibilities": ["Lock the stock system when away"],
	"levels": [
		{
			"grade": GRADE,
			"level_title": "Senior Chef",
			"extra_responsibilities": ["Train junior chefs"],
			"extra_authority": ["Order stock up to USD 2,000"],
			"extra_requirements": ["Five years as a chef"],
		}
	],
	"notes_for_reviewer": "Check the stock limits.",
}


def setup_jd():
	setup_company()
	if not frappe.db.exists("Designation", CHEF):
		frappe.get_doc({"doctype": "Designation", "designation_name": CHEF}).insert()
	if not frappe.db.exists("Employee Grade", GRADE):
		frappe.get_doc({"doctype": "Employee Grade", "__newname": GRADE}).insert()
	frappe.db.set_value("Workflow", "Job Description Approval", "send_email_alert", 0)
	frappe.clear_document_cache("Workflow", "Job Description Approval")
	settings = frappe.get_doc("HR Document Settings", COMPANY)
	settings.update(
		{
			"ai_enabled": 1,
			"ai_api_key": "sk-ant-test-not-a-real-key",
			"ai_model": "claude-opus-5-5",
			"ai_monthly_token_budget": 0,
			"ai_industry": "Resort hospitality",
		}
	)
	settings.save()


def new_jd(designation: str = CHEF, **values):
	return frappe.get_doc(
		{
			"doctype": "Job Description",
			"company": COMPANY,
			"designation": designation,
			"purpose": "Cooks.",
			"responsibilities": "<ul><li>Cook</li></ul>",
			"qualifications": "<ul><li>Diploma</li></ul>",
			**values,
		}
	).insert()


def approve(doc):
	for action in ("Submit for Review", "Approve", "Approve"):
		doc = apply_workflow(doc, action)
	return frappe.get_doc("Job Description", doc.name)


def open_draft(designation: str = CHEF):
	"""Tests share one transaction, so reuse an open draft left by an earlier test."""
	name = frappe.db.get_value(
		"Job Description",
		{
			"company": COMPANY,
			"designation": designation,
			"status": ("in", ("Draft", "HR Review", "Department Head Review")),
		},
	)
	return frappe.get_doc("Job Description", name) if name else new_jd(designation)


def acks(jd, **filters):
	return frappe.get_all(
		"Document Acknowledgement",
		filters={"document_type": "Job Description", "document_name": jd.name, **filters},
		fields=["name", "employee", "status", "reason"],
	)


def fake_model(data, tokens=1200, sources=()):
	def call(settings, kind, inputs, usage):
		usage.input_tokens += tokens // 2
		usage.output_tokens += tokens - tokens // 2
		usage.served_by.add("claude-opus-5-5")
		return data, list(sources)

	return patch.object(drafting, "call_model", side_effect=call)


class TestJobDescription(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		setup_jd()
		self.chef = employee_with_user("hrd-jd-chef@example.com", designation=CHEF)

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_approval_starts_acknowledgements_and_versions_supersede(self):
		v1 = approve(open_draft())
		self.assertEqual(v1.status, "Approved")
		self.assertEqual(v1.current_round, f"v{v1.version}")
		self.assertIn(self.chef, [a.employee for a in acks(v1, status="Pending")])

		v2 = frappe.get_doc("Job Description", make_new_version(v1.name))
		self.assertEqual(v2.version, v1.version + 1)
		self.assertEqual(v2.previous_version, v1.name)
		v2.purpose = "Leads the hot kitchen."
		v2.save()
		v2 = approve(v2)

		self.assertEqual(frappe.db.get_value("Job Description", v1.name, "status"), "Superseded")
		self.assertFalse(acks(v1, status=("in", ("Pending", "Overdue"))))
		self.assertIn(self.chef, [a.employee for a in acks(v2, status="Pending")])

	def test_only_one_open_version(self):
		open_draft()
		self.assertRaises(frappe.ValidationError, new_jd)

	def test_incomplete_draft_cannot_reach_department_head(self):
		designation = "HRD Test Steward"
		if not frappe.db.exists("Designation", designation):
			frappe.get_doc({"doctype": "Designation", "designation_name": designation}).insert()
		doc = new_jd(designation, qualifications="")
		doc = apply_workflow(doc, "Submit for Review")
		self.assertRaises(frappe.ValidationError, apply_workflow, doc, "Approve")

	def test_approved_content_is_locked(self):
		jd = frappe.db.get_value("Job Description", {"designation": CHEF, "status": "Approved"})
		doc = frappe.get_doc("Job Description", jd) if jd else approve(open_draft())
		doc.purpose = "Something else."
		self.assertRaises(frappe.ValidationError, doc.save)

	def test_contract_links_current_job_description(self):
		jd = (
			frappe.db.get_value("Job Description", {"designation": CHEF, "status": "Approved"})
			or approve(open_draft()).name
		)
		self.assertEqual(build_contract(self.chef).job_description, jd)

	def test_employee_sees_and_acknowledges_own_job_description(self):
		jd = (
			frappe.db.get_value("Job Description", {"designation": CHEF, "status": "Approved"})
			or approve(open_draft()).name
		)
		other = employee_with_user("hrd-jd-other@example.com")  # a different designation

		frappe.set_user("hrd-jd-chef@example.com")
		mine = portal.get_my_documents()["job_descriptions"]
		self.assertEqual([j["name"] for j in mine], [jd])
		self.assertIn("Cook", portal.get_job_description(jd)["body"])
		portal.acknowledge(mine[0]["ack"])

		frappe.set_user("hrd-jd-other@example.com")
		self.assertFalse(portal.get_my_documents()["job_descriptions"])
		self.assertRaises(frappe.PermissionError, portal.get_job_description, jd)
		frappe.set_user("Administrator")
		self.assertEqual(
			frappe.db.get_value("Document Acknowledgement", mine[0]["ack"], "status"), "Acknowledged"
		)
		self.assertTrue(other)

	def test_moving_designation_supersedes_open_acknowledgement(self):
		jd = (
			frappe.db.get_value("Job Description", {"designation": CHEF, "status": "Approved"})
			or approve(open_draft()).name
		)
		cook = employee("hrd-jd-mover@example.com", designation=CHEF)
		row = frappe.db.get_value(
			"Document Acknowledgement", {"employee": cook, "document_name": jd, "status": "Pending"}
		)
		self.assertTrue(row)
		emp = frappe.get_doc("Employee", cook)
		emp.designation = "HRD Test Officer"
		emp.save()
		self.assertEqual(frappe.db.get_value("Document Acknowledgement", row, "status"), "Superseded")


class TestAIDrafting(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		setup_jd()

	def test_draft_fills_job_description(self):
		doc = open_draft()
		with fake_model(JD_DRAFT) as model:
			request = drafting.request_draft(
				"Job Description", doc.name, notes="Main restaurant", grades=[GRADE]
			)
		inputs = model.call_args.args[2]
		self.assertEqual(inputs["designation"], CHEF)
		self.assertEqual(inputs["grades"], [GRADE])
		self.assertNotIn("employee", " ".join(inputs))

		req = frappe.get_doc("AI Draft Request", request)
		self.assertEqual(req.status, "Applied", req.error)
		self.assertEqual(req.tokens_used, 1200)
		self.assertEqual(req.prompt_version, "v1")

		doc.reload()
		self.assertTrue(doc.ai_generated)
		self.assertEqual(doc.ai_draft_request, request)
		self.assertIn("Run the pass during service", doc.responsibilities)
		self.assertIn("<strong>Required</strong>", doc.qualifications)
		level = next(r for r in doc.levels if r.employee_grade == GRADE)
		self.assertEqual(level.level_title, "Senior Chef")
		self.assertEqual(doc.status, "Draft")

	def test_personal_data_is_rejected(self):
		doc = open_draft()
		someone = employee("hrd-jd-private@example.com")
		with fake_model(JD_DRAFT) as model:
			self.assertRaises(
				frappe.ValidationError,
				drafting.request_draft,
				"Job Description",
				doc.name,
				notes=f"Like {someone} but more senior",
			)
		model.assert_not_called()

	def test_budget_stops_requests(self):
		doc = open_draft()
		with fake_model(JD_DRAFT, tokens=5000):
			drafting.request_draft("Job Description", doc.name)
		frappe.db.set_value("HR Document Settings", COMPANY, "ai_monthly_token_budget", 1000)
		with fake_model(JD_DRAFT) as model:
			self.assertRaises(frappe.ValidationError, drafting.request_draft, "Job Description", doc.name)
		model.assert_not_called()

	def test_disabled_ai_refuses(self):
		frappe.db.set_value("HR Document Settings", COMPANY, "ai_enabled", 0)
		self.assertRaises(
			frappe.ValidationError, drafting.request_draft, "Job Description", open_draft().name
		)

	def test_policy_draft_keeps_footer_and_sources(self):
		name = frappe.db.get_value("HR Policy", {"company": COMPANY, "policy_code": "ISP-05"})
		draft = {
			"summary": "How we classify information.",
			"sections": [{"heading": "Purpose", "paragraphs": ["Protect information."], "bullets": []}],
			"iso_controls_covered": ["A.5.12"],
			"notes_for_reviewer": "",
		}
		sources = [{"url": "https://www.iso.org/standard/27001", "title": "ISO/IEC 27001:2022"}]
		with fake_model(draft, sources=sources):
			request = drafting.request_draft("HR Policy", name, notes="Keep it short")
		self.assertEqual(frappe.db.get_value("AI Draft Request", request, "status"), "Applied")
		policy = frappe.get_doc("HR Policy", name)
		self.assertIn("<h3>Purpose</h3>", policy.body)
		self.assertIn("<h3>Compliance</h3>", policy.body)
		self.assertIn("iso.org", policy.ai_sources)
		self.assertIn("lawyer", policy.ai_notes)

	def test_clause_with_unknown_placeholder_fails_without_changes(self):
		clause = frappe.get_doc(
			{
				"doctype": "Contract Clause",
				"clause_code": "HRD-TEST-AI",
				"title": "Test",
				"jurisdiction": "Maldives",
				"residency": "Both",
				"status": "Draft",
				"body": "<p>Original</p>",
			}
		).insert()
		bad = {"title": "Test", "body": "<p>{{ salary_of_employee }}</p>", "notes_for_reviewer": ""}
		with fake_model(bad):
			request = drafting.request_draft("Contract Clause", clause.name)
		req = frappe.get_doc("AI Draft Request", request)
		self.assertEqual(req.status, "Failed")
		self.assertIn("salary_of_employee", req.error)
		self.assertEqual(frappe.db.get_value("Contract Clause", clause.name, "body"), "<p>Original</p>")

		good = {
			"title": "Test",
			"body": "<p>Pay: {{ money(doc.basic_salary) }}</p>",
			"notes_for_reviewer": "",
		}
		with fake_model(good):
			request = drafting.request_draft("Contract Clause", clause.name)
		self.assertEqual(frappe.db.get_value("AI Draft Request", request, "status"), "Applied")
		self.assertTrue(frappe.db.get_value("Contract Clause", clause.name, "ai_generated"))
