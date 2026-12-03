"""Render an Employee Contract from its Contract Template into HTML."""

import frappe
from frappe import _
from frappe.utils import cstr, flt, fmt_money, formatdate, money_in_words
from frappe.utils.safe_exec import safe_eval


def get_context(doc) -> dict:
	"""Jinja context available to clause bodies, preamble and closing text."""
	company = frappe.get_cached_doc("Company", doc.company)
	settings = frappe.db.get_value("HR Document Settings", doc.company, "*", as_dict=True) or frappe._dict()

	def money(value, currency=None):
		# Currency code, not symbol: some symbols (e.g. MVR) do not render in every font.
		return f"{currency or doc.currency} {fmt_money(flt(value), precision=2)}"

	def date(value):
		return formatdate(value, "d MMMM yyyy") if value else ""

	def words(value, currency=None):
		return money_in_words(flt(value), currency or doc.currency)

	return {
		"doc": doc,
		"employee": frappe.get_cached_doc("Employee", doc.employee),
		"company": company,
		"jurisdiction": frappe.get_cached_doc("Jurisdiction", doc.jurisdiction),
		"settings": settings,
		"department_name": frappe.db.get_value("Department", doc.department, "department_name")
		if doc.department
		else "",
		"money": money,
		"date": date,
		"words": words,
		"_": _,
	}


def clause_applies(clause, doc, context: dict) -> bool:
	if clause.residency not in (None, "", "Both") and clause.residency != doc.residency:
		return False
	condition = cstr(clause.condition).strip()
	if not condition:
		return True
	try:
		return bool(safe_eval(condition, None, {"doc": doc, "employee": context["employee"]}))
	except Exception:
		frappe.throw(
			_("The condition on clause {0} could not be evaluated: {1}").format(
				frappe.bold(clause.name), condition
			),
			title=_("Invalid Clause Condition"),
		)


def get_included_clauses(doc, context: dict | None = None) -> list:
	context = context or get_context(doc)
	template = frappe.get_cached_doc("Contract Template", doc.contract_template)
	clauses = []
	for row in template.clauses:
		clause = frappe.get_cached_doc("Contract Clause", row.clause)
		if clause.status == "Retired":
			continue
		if clause_applies(clause, doc, context):
			clauses.append(clause)
	return clauses


def render(text: str | None, context: dict) -> str:
	return frappe.render_template(cstr(text), context) if text else ""


def render_contract_html(doc) -> str:
	"""Full contract body: title, preamble, numbered clauses, closing and signature block."""
	if isinstance(doc, str):
		doc = frappe.get_doc("Employee Contract", doc)
	if not doc.contract_template:
		return ""

	context = get_context(doc)
	template = frappe.get_cached_doc("Contract Template", doc.contract_template)
	parts = [
		'<div class="hrd-contract">',
		f'<h1 class="hrd-title">{render(template.document_title, context)}</h1>',
	]

	if template.preamble:
		parts.append(f'<div class="hrd-preamble">{render(template.preamble, context)}</div>')

	for number, clause in enumerate(get_included_clauses(doc, context), start=1):
		parts.append(
			'<div class="hrd-clause">'
			f'<h3 class="hrd-clause-title">{number}. {frappe.utils.escape_html(clause.title)}</h3>'
			f"{render(clause.body, context)}"
			"</div>"
		)

	if template.closing:
		parts.append(f'<div class="hrd-closing">{render(template.closing, context)}</div>')

	parts.append(signature_block(doc, context))
	parts.append("</div>")
	return "".join(parts)


def signature_block(doc, context: dict) -> str:
	settings = context["settings"]
	esc = frappe.utils.escape_html
	signatory = esc(settings.get("signatory_name") or "")
	title = esc(settings.get("signatory_title") or _("Authorised Signatory"))
	return (
		'<table class="hrd-signatures" style="width:100%;margin-top:40px;">'
		"<tr>"
		f'<td style="width:50%;vertical-align:top;padding-right:24px;">'
		f"<p><strong>{_('For and on behalf of')} {esc(doc.company)}</strong></p>"
		"<p><br><br>______________________________</p>"
		f"<p>{signatory}<br>{title}</p><p>{_('Date')}: ____________________</p></td>"
		f'<td style="width:50%;vertical-align:top;">'
		f"<p><strong>{_('Employee')}</strong></p>"
		"<p><br><br>______________________________</p>"
		f"<p>{esc(doc.employee_name or '')}<br>{esc(doc.designation or '')}</p>"
		f"<p>{_('Date')}: ____________________</p></td>"
		"</tr></table>"
	)
