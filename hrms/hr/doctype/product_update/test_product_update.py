# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import getdate

from hrms.hr.doctype.product_update.product_update import get_whats_new_context, parse_commit_subject


class TestProductUpdate(IntegrationTestCase):
	def setUp(self):
		frappe.db.delete("Product Update")

	def test_parse_commit_subject(self):
		self.assertEqual(
			parse_commit_subject("feat(leave): allow half day on the last day (#5601)"),
			{"title": "Allow half day on the last day", "update_type": "New Feature", "area": "Leave"},
		)
		self.assertEqual(
			parse_commit_subject("fix(salary_slip): deduct all remaining tax in the relieving month"),
			{
				"title": "Deduct all remaining tax in the relieving month",
				"update_type": "Bug Fix",
				"area": "Payroll",
			},
		)
		self.assertEqual(parse_commit_subject("perf: faster checkin list")["update_type"], "Improvement")
		self.assertEqual(parse_commit_subject("fix!: breaking fix")["area"], "General")

		# Internal or non-conventional commits are skipped
		for subject in (
			"chore: bump deps",
			"test(salary_slip): add case",
			"fix(docker): stop the container when bench start exits",
			"Merge pull request #1 from x/y",
			"random message",
			"feat: ",
		):
			self.assertIsNone(parse_commit_subject(subject), subject)

	def test_whats_new_context(self):
		def make(**kwargs):
			return frappe.get_doc({"doctype": "Product Update", "title": "Test", **kwargs}).insert()

		draft = make(status="Released", published=0, release_date="2026-11-01")
		fix = make(status="Released", published=1, update_type="Bug Fix", release_date="2026-11-02")
		feature = make(status="Released", published=1, update_type="New Feature", release_date="2026-12-01")
		planned = make(status="Planned", published=1, release_date="2026-12-01", version="1.0")
		in_progress = make(status="In Progress", published=1)

		# Unreleased entries never carry a release date or version
		self.assertIsNone(planned.release_date)
		self.assertIsNone(planned.version)

		context = get_whats_new_context()
		released = [e.name for g in context["release_groups"] for e in g["entries"]]
		self.assertNotIn(draft.name, released)
		self.assertLess(released.index(feature.name), released.index(fix.name))  # newest first

		labels = [g["label"] for g in context["release_groups"]]
		self.assertLess(labels.index("December 2026"), labels.index("November 2026"))

		soon = [e.name for e in context["coming_soon"]]
		self.assertLess(soon.index(in_progress.name), soon.index(planned.name))
		self.assertEqual(getdate(context["latest_release_date"]), getdate("2026-12-01"))
