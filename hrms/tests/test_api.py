import frappe
from frappe.tests.classes.context_managers import freeze_time

from erpnext.setup.doctype.employee.test_employee import make_employee

from hrms.api import (
	get_company_currencies,
	get_expense_approval_details,
	get_holidays_for_employee,
	get_leave_approval_details,
	get_shift_request_approvers,
	get_todays_birthdays,
)
from hrms.overrides.employee_master import get_timeline_data
from hrms.tests.utils import HRMSTestSuite, make_company_restricted_user
from hrms.utils.holiday_list import get_holiday_list_for_employee


class TestAPI(HRMSTestSuite):
	def test_get_company_currencies_respects_company_scope(self):
		companies = get_company_currencies()
		self.assertIn("_Test Company", companies)
		self.assertIn("_Test Company 1", companies)
		self.assertEqual(
			companies["_Test Company"][0], frappe.db.get_value("Company", "_Test Company", "default_currency")
		)

		user = "test_scoped_employee@example.com"
		make_employee(user, company="_Test Company")
		make_company_restricted_user(user, "_Test Company", role="Employee")
		frappe.set_user(user)
		try:
			companies = get_company_currencies()
		finally:
			frappe.set_user("Administrator")

		self.assertEqual(list(companies), ["_Test Company"])

	def test_get_todays_birthdays(self):
		viewer = "test_birthday_viewer@example.com"
		make_employee(viewer, company="_Test Company", date_of_birth="1990-01-01")
		celebrant = make_employee(
			"test_birthday_celebrant@example.com", company="_Test Company", date_of_birth="1991-03-15"
		)
		hidden = make_employee(
			"test_birthday_hidden@example.com", company="_Test Company", date_of_birth="1992-03-15"
		)
		frappe.db.set_value("Employee", hidden, "hide_birthday_in_app", 1)
		other_company = make_employee(
			"test_birthday_other_co@example.com", company="_Test Company 1", date_of_birth="1993-03-15"
		)
		leap = make_employee("test_birthday_leap@example.com", company="_Test Company", date_of_birth="1992-02-29")

		frappe.set_user(viewer)
		try:
			with freeze_time("2026-03-15"):
				result = get_todays_birthdays()
			names = [d.name for d in result]
			self.assertIn(celebrant, names)
			self.assertNotIn(hidden, names)
			self.assertNotIn(other_company, names)
			self.assertNotIn("date_of_birth", result[0])

			# Feb 29 birthdays show on Feb 28 in non-leap years, and on Feb 29 in leap years
			with freeze_time("2027-02-28"):
				self.assertIn(leap, [d.name for d in get_todays_birthdays()])
			with freeze_time("2028-02-28"):
				self.assertNotIn(leap, [d.name for d in get_todays_birthdays()])
		finally:
			frappe.set_user("Administrator")

	def test_get_timeline_data_only_for_employee(self):
		employee = make_employee("test_timeline_employee@example.com", company="_Test Company")
		self.assertIn("timeline_data", get_timeline_data("Employee", employee))
		self.assertRaises(frappe.ValidationError, get_timeline_data, "Company", "_Test Company")

	def test_employee_can_load_own_holidays_and_approvers(self):
		user = "test_pwa_employee@example.com"
		employee = make_employee(user, company="_Test Company")
		self.assertTrue(frappe.db.get_value("Employee", employee, "department"))
		self.assertTrue(get_holiday_list_for_employee(employee, raise_exception=False))

		frappe.set_user(user)
		try:
			self.assertIsInstance(get_holidays_for_employee(employee), list)
			self.assertIn("department_approvers", get_leave_approval_details(employee))
			self.assertIn("department_approvers", get_expense_approval_details(employee))
			get_shift_request_approvers(employee)
		finally:
			frappe.set_user("Administrator")
