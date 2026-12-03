"""The job description as one HTML document: used by the print format, the Word export and the portal."""

import frappe
from frappe import _
from frappe.utils import cstr, escape_html

SECTIONS = (
	("purpose", _("Purpose of the Role")),
	("responsibilities", _("Key Responsibilities")),
	("kpis", _("Key Performance Indicators")),
	("authority", _("Authority and Decision Limits")),
	("qualifications", _("Qualifications and Experience")),
	("skills", _("Skills and Competencies")),
	("working_conditions", _("Working Conditions")),
	("infosec_responsibilities", _("Information Security Responsibilities")),
)


def render_jd_html(doc) -> str:
	if isinstance(doc, str):
		doc = frappe.get_doc("Job Description", doc)

	def name_of(doctype, value, field):
		return frappe.db.get_value(doctype, value, field) if value else ""

	identity = [
		(_("Job title"), doc.designation),
		(_("Department"), name_of("Department", doc.department, "department_name")),
		(_("Reports to"), doc.reports_to or ""),
		(
			_("Direct reports"),
			", ".join(line.strip() for line in cstr(doc.direct_reports).splitlines() if line.strip()),
		),
		(_("Location"), doc.location or ""),
		(_("Employment category"), doc.employment_category or ""),
	]
	parts = ["<table class='hrd-meta'>"]
	for label, value in identity:
		if value:
			parts.append(
				f"<tr><td class='k'>{escape_html(label)}</td><td>{escape_html(cstr(value))}</td></tr>"
			)
	parts.append("</table>")

	for field, heading in SECTIONS:
		value = cstr(doc.get(field)).strip()
		if not value:
			continue
		if field == "purpose":
			value = f"<p>{escape_html(value)}</p>"
		parts.append(f"<h3>{escape_html(heading)}</h3>{value}")

	for level in doc.levels or []:
		title = level.level_title or level.employee_grade
		parts.append(f"<h3>{escape_html(_('Level: {0}').format(title))}</h3>")
		if cstr(level.extra_responsibilities).strip():
			parts.append(
				f"<p><strong>{escape_html(_('Additional responsibilities'))}</strong></p>{level.extra_responsibilities}"
			)
		if cstr(level.extra_authority).strip():
			parts.append(
				f"<p><strong>{escape_html(_('Wider authority'))}</strong></p><p>{escape_html(level.extra_authority)}</p>"
			)
		if cstr(level.extra_requirements).strip():
			parts.append(
				f"<p><strong>{escape_html(_('Additional requirements'))}</strong></p>{level.extra_requirements}"
			)
	return "".join(parts)
