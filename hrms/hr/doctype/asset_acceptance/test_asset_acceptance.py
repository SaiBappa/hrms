# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

from unittest.mock import patch

import frappe

from erpnext.setup.doctype.employee.test_employee import make_employee

from hrms.hr.doctype.asset_acceptance.asset_acceptance import accept_asset, get_my_assets, sync_asset
from hrms.tests.test_utils import create_company
from hrms.tests.utils import HRMSTestSuite


def _make_asset(company: str) -> str:
	"""A bare Asset row: sync_asset only reads asset.custodian, so we skip the asset purchase flow."""
	name = frappe.generate_hash(length=10)
	frappe.db.sql(
		"insert into `tabAsset` (name, asset_name, company, docstatus, creation, modified) values (%s, %s, %s, 1, now(), now())",
		(name, "Test Laptop", company),
	)
	return name


@patch("hrms.hr.doctype.asset_acceptance.asset_acceptance.notify_employee", lambda *a: None)
@patch("hrms.hr.doctype.asset_acceptance.asset_acceptance.add_activity", lambda *a: None)
class TestAssetAcceptance(HRMSTestSuite):
	def setUp(self):
		self.company = create_company().name
		self.asset = _make_asset(self.company)
		self.emp_a = make_employee("asset_a@example.com", company=self.company)
		self.emp_b = make_employee("asset_b@example.com", company=self.company)

	def assign(self, employee):
		frappe.db.set_value("Asset", self.asset, "custodian", employee)
		sync_asset(self.asset)

	def rows(self):
		return frappe.get_all(
			"Asset Acceptance",
			filters={"asset": self.asset},
			fields=["employee", "status", "accepted_on", "returned_on"],
			order_by="creation",
		)

	def test_assignment_creates_pending_row_once(self):
		self.assign(self.emp_a)
		sync_asset(self.asset)
		rows = self.rows()
		self.assertEqual(len(rows), 1)
		self.assertEqual((rows[0].employee, rows[0].status), (self.emp_a, "Pending"))

	def test_accept_records_time_and_declaration(self):
		self.assign(self.emp_a)
		frappe.set_user("asset_a@example.com")
		try:
			mine = get_my_assets()["assets"]
			self.assertTrue(mine[0].issued_on_display)
			self.assertIn("liable", mine[0].declaration)
			result = accept_asset(mine[0].name)
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(result["status"], "Accepted")
		row = frappe.get_doc("Asset Acceptance", mine[0].name)
		self.assertTrue(row.accepted_on)
		self.assertEqual(row.accepted_by, "asset_a@example.com")
		self.assertIn("good condition", row.declaration)

	def test_other_employee_cannot_accept(self):
		self.assign(self.emp_a)
		name = frappe.db.get_value("Asset Acceptance", {"asset": self.asset}, "name")
		frappe.set_user("asset_b@example.com")
		try:
			self.assertRaises(frappe.PermissionError, accept_asset, name)
		finally:
			frappe.set_user("Administrator")

	def test_reassignment_returns_accepted_and_cancels_pending(self):
		self.assign(self.emp_a)
		frappe.get_doc("Asset Acceptance", {"asset": self.asset}).accept(user="Administrator")
		self.assign(self.emp_b)
		self.assign(self.emp_a)

		statuses = [(r.employee, r.status) for r in self.rows()]
		self.assertEqual(
			statuses,
			[(self.emp_a, "Returned"), (self.emp_b, "Cancelled"), (self.emp_a, "Pending")],
		)

	def test_unassignment_marks_returned(self):
		self.assign(self.emp_a)
		frappe.get_doc("Asset Acceptance", {"asset": self.asset}).accept(user="Administrator")
		self.assign(None)
		row = self.rows()[0]
		self.assertEqual(row.status, "Returned")
		self.assertTrue(row.returned_on)
