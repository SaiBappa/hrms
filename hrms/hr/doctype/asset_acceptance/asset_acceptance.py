# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

"""Employee acceptance of assets assigned to them.

ERPNext records who holds an asset in `Asset.custodian`, which only Asset Movement changes (an asset
submitted with a custodian creates its own Asset Movement). After every Asset Movement submit or cancel,
`sync_asset_movement` brings the Asset Acceptance rows in step with each asset's custodian:

- a new custodian gets a Pending row and a notification asking them to accept the asset;
- a Pending row for someone who no longer holds the asset is Cancelled;
- an Accepted row for someone who no longer holds the asset is marked Returned.

The employee accepts from /my-assets. Acceptance stores the time, the user, their IP address and the
exact declaration text they agreed to.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from zoneinfo import ZoneInfo

from frappe.utils import format_date, format_datetime, get_datetime, get_system_timezone, get_url, now_datetime

OPEN = ("Pending", "Accepted")


def get_declaration(contract_end_date=None) -> str:
	contract = (
		_("before the end of my contract period ({0})").format(format_date(contract_end_date))
		if contract_end_date
		else _("before the end of my contract period")
	)
	return "\n".join(
		[
			_("I confirm that I have received this asset in good condition."),
			_("I will take care of the asset and use it responsibly."),
			_("I understand that I will be liable for any damage to or loss of the asset while it is in my custody."),
			_("I will hand over the asset {0}, or before I go on leave, whichever comes first.").format(contract),
		]
	)


class AssetAcceptance(Document):
	def validate(self):
		if self.status == "Accepted" and not self.accepted_on:
			frappe.throw(_("Accepted On is required for an accepted asset"))

	def accept(self, user: str | None = None):
		if self.status != "Pending":
			frappe.throw(_("This asset is {0} and cannot be accepted.").format(_(self.status)))

		self.status = "Accepted"
		self.accepted_on = now_datetime()
		self.accepted_by = user or frappe.session.user
		self.ip_address = getattr(frappe.local, "request_ip", None)
		self.declaration = get_declaration(self.contract_end_date)
		self.save(ignore_permissions=True)

		add_activity(
			self.asset,
			_("Asset accepted by Employee {0} on {1}").format(
				frappe.utils.get_link_to_form("Employee", self.employee),
				frappe.utils.format_datetime(self.accepted_on),
			),
		)


# ---------------------------------------------------------------------- syncing with Asset Movement


def sync_asset_movement(doc, method=None):
	"""doc_events hook for Asset Movement on_submit and on_cancel."""
	for asset in {row.asset for row in doc.assets if row.asset}:
		sync_asset(asset, movement=doc.name if doc.docstatus == 1 else None)


def sync_asset(asset: str, movement: str | None = None):
	custodian = frappe.db.get_value("Asset", asset, "custodian") or None
	open_rows = frappe.get_all(
		"Asset Acceptance",
		filters={"asset": asset, "status": ("in", OPEN)},
		fields=["name", "employee", "status"],
	)

	for row in open_rows:
		if row.employee == custodian:
			continue
		if row.status == "Pending":
			frappe.db.set_value("Asset Acceptance", row.name, "status", "Cancelled")
		else:
			frappe.db.set_value(
				"Asset Acceptance", row.name, {"status": "Returned", "returned_on": now_datetime()}
			)

	if custodian and not any(row.employee == custodian for row in open_rows):
		acceptance = frappe.get_doc(
			{
				"doctype": "Asset Acceptance",
				"asset": asset,
				"employee": custodian,
				"status": "Pending",
				"issued_on": now_datetime(),
				"asset_movement": movement,
			}
		).insert(ignore_permissions=True)
		notify_employee(acceptance)


def notify_employee(acceptance):
	if not acceptance.user:
		return

	from frappe.desk.doctype.notification_log.notification_log import enqueue_create_notification

	subject = _("Please accept the asset assigned to you: {0}").format(acceptance.asset_name or acceptance.asset)
	link = get_url("/my-assets")
	enqueue_create_notification(
		acceptance.user,
		{
			"type": "Alert",
			"document_type": "Asset Acceptance",
			"document_name": acceptance.name,
			"subject": subject,
			"link": "/my-assets",
			"email_content": _(
				"{0} ({1}) has been assigned to you. Please review and accept it at <a href='{2}'>{2}</a>."
			).format(frappe.bold(acceptance.asset_name or acceptance.asset), acceptance.asset, link),
		},
	)


def add_activity(asset: str, subject: str):
	try:
		from erpnext.assets.doctype.asset_activity.asset_activity import add_asset_activity
	except ImportError:
		return
	add_asset_activity(asset, subject)


# ---------------------------------------------------------------------- employee API (/my-assets)


def _current_employee() -> str:
	employee = frappe.db.get_value("Employee", {"user_id": frappe.session.user}, "name")
	if not employee:
		frappe.throw(_("Your user account is not linked to an employee record."), frappe.PermissionError)
	return employee


def _user_time_zone() -> str:
	return frappe.db.get_value("User", frappe.session.user, "time_zone") or get_system_timezone()


def _in_user_time_zone(value) -> str | None:
	"""Datetimes are stored in the system time zone; portal pages have no client-side conversion."""
	if not value:
		return None
	value = get_datetime(value).replace(tzinfo=ZoneInfo(get_system_timezone()))
	return format_datetime(value.astimezone(ZoneInfo(_user_time_zone())).replace(tzinfo=None))


@frappe.whitelist()
def get_my_assets() -> dict:
	"""Assets the current user holds or has held, newest first."""
	rows = frappe.get_all(
		"Asset Acceptance",
		filters={"employee": _current_employee(), "status": ("!=", "Cancelled")},
		fields=[
			"name",
			"asset",
			"asset_name",
			"item_code",
			"asset_category",
			"status",
			"issued_on",
			"accepted_on",
			"returned_on",
			"contract_end_date",
			"declaration",
		],
		order_by="issued_on desc",
	)
	rank = {"Pending": 0, "Accepted": 1, "Returned": 2}
	rows.sort(key=lambda row: rank.get(row.status, 3))  # stable, so issued_on desc holds within a status
	for row in rows:
		if row.status == "Pending":
			row.declaration = get_declaration(row.contract_end_date)
		for field in ("issued_on", "accepted_on", "returned_on"):
			row[f"{field}_display"] = _in_user_time_zone(row[field])
	return {"assets": rows, "time_zone": _user_time_zone()}


@frappe.whitelist(methods=["POST"])
def accept_asset(name: str) -> dict:
	acceptance = frappe.get_doc("Asset Acceptance", name)
	if acceptance.employee != _current_employee():
		frappe.throw(_("You can only accept assets assigned to you."), frappe.PermissionError)
	acceptance.accept()
	return {
		"status": acceptance.status,
		"accepted_on": acceptance.accepted_on,
		"accepted_on_display": _in_user_time_zone(acceptance.accepted_on),
	}


# ---------------------------------------------------------------------- desk (Asset form)


@frappe.whitelist()
def get_asset_acceptance(asset: str) -> dict | None:
	"""The open acceptance for an asset's current custodian, shown on the Asset form."""
	frappe.has_permission("Asset", "read", asset, throw=True)
	return frappe.db.get_value(
		"Asset Acceptance",
		{"asset": asset, "status": ("in", OPEN)},
		["name", "employee", "employee_name", "status", "issued_on", "accepted_on"],
		as_dict=True,
		order_by="creation desc",
	)
