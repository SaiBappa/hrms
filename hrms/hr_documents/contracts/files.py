"""PDF and Word (.docx) files for approved contracts, branded per company."""

import io
import os

import frappe
from bs4 import BeautifulSoup, NavigableString, Tag
from frappe import _
from frappe.utils.file_manager import save_file

PRINT_FORMAT = "Employee Contract"


def queue_contract_files(name: str) -> None:
	frappe.enqueue(
		generate_contract_files,
		name=name,
		queue="short",
		enqueue_after_commit=True,
		now=frappe.flags.in_test,
	)


@frappe.whitelist()
def regenerate_files(name: str) -> None:
	doc = frappe.get_doc("Employee Contract", name)
	doc.check_permission("write")
	if doc.docstatus != 1:
		frappe.throw(_("Files are generated once the contract is approved. Use Preview for drafts."))
	_generate_contract_files(name)


def generate_contract_files(name: str) -> None:
	"""Build and attach the PDF and Word files. A failure is logged, never blocks the approval."""
	try:
		_generate_contract_files(name)
	except Exception:
		frappe.log_error(
			title=f"Contract files failed for {name}",
			reference_doctype="Employee Contract",
			reference_name=name,
		)
		if frappe.flags.in_test:
			raise


def _generate_contract_files(name: str) -> None:
	doc = frappe.get_doc("Employee Contract", name)
	base = f"{doc.name}-{frappe.scrub(doc.employee_name or doc.employee)}"

	pdf = frappe.get_print(
		"Employee Contract", doc.name, print_format=PRINT_FORMAT, as_pdf=True, letterhead=doc.letter_head
	)
	pdf_file = _attach(doc, f"{base}.pdf", pdf)

	docx_file = _attach(doc, f"{base}.docx", build_docx(doc))

	doc.db_set({"pdf_file": pdf_file, "docx_file": docx_file}, update_modified=False)


def _attach(doc, filename: str, content: bytes) -> str:
	for old in frappe.get_all(
		"File",
		filters={"attached_to_doctype": doc.doctype, "attached_to_name": doc.name, "file_name": filename},
		pluck="name",
	):
		frappe.delete_doc("File", old, ignore_permissions=True)
	file = save_file(filename, content, doc.doctype, doc.name, is_private=1)
	return file.file_url


# ---------------------------------------------------------------------- Word


def _hex_to_rgb(value: str | None):
	from docx.shared import RGBColor

	value = (value or "").lstrip("#")
	if len(value) != 6:
		return None
	return RGBColor.from_string(value.upper())


def _local_path(file_url: str | None) -> str | None:
	if not file_url:
		return None
	try:
		path = frappe.get_doc("File", {"file_url": file_url}).get_full_path()
	except Exception:
		return None
	return path if os.path.exists(path) else None


def build_docx(doc) -> bytes:
	return html_to_docx(doc.contract_body or "", doc.company)


def html_to_docx(html: str, company: str, title: str | None = None) -> bytes:
	"""Branded Word document for any HTML body, using the company's HR Document Settings."""
	from docx import Document as DocxDocument
	from docx.shared import Cm, Pt

	settings = frappe.db.get_value("HR Document Settings", company, "*", as_dict=True) or frappe._dict()
	colour = _hex_to_rgb(settings.primary_colour)
	font = settings.font_family or "Inter"

	document = DocxDocument()
	style = document.styles["Normal"]
	style.font.name = font
	style.font.size = Pt(10.5)
	for level in (1, 2, 3, 4):
		heading = document.styles[f"Heading {level}"]
		heading.font.name = font
		if colour:
			heading.font.color.rgb = colour

	section = document.sections[0]
	section.left_margin = section.right_margin = Cm(2.2)

	logo = _local_path(settings.logo)
	if logo:
		section.header.paragraphs[0].add_run().add_picture(logo, height=Cm(1.6))
	if settings.footer_text:
		footer = section.footer.paragraphs[0]
		footer.text = settings.footer_text
		for run in footer.runs:
			run.font.size = Pt(8)

	if title:
		document.add_heading(title, level=0)
	soup = BeautifulSoup(html or "", "html.parser")
	_HtmlToDocx(document).walk(soup)

	buffer = io.BytesIO()
	document.save(buffer)
	return buffer.getvalue()


class _HtmlToDocx:
	"""Small HTML -> python-docx converter for the markup our templates produce."""

	def __init__(self, document):
		self.document = document

	def walk(self, node, container=None):
		for child in node.children:
			if isinstance(child, NavigableString):
				text = str(child).strip()
				if text:
					self.document.add_paragraph(text)
				continue
			if not isinstance(child, Tag):
				continue
			name = child.name
			if name in ("h1", "h2", "h3", "h4"):
				level = 0 if name == "h1" else int(name[1]) - 1
				self.document.add_heading(child.get_text(" ", strip=True), level=level)
			elif name == "p":
				self.inline(self.document.add_paragraph(), child)
			elif name in ("ul", "ol"):
				self.list(child)
			elif name == "table":
				self.table(child)
			elif name == "br":
				self.document.add_paragraph()
			else:
				self.walk(child)

	def inline(self, paragraph, node, bold=False, italic=False):
		for child in node.children:
			if isinstance(child, NavigableString):
				text = str(child)
				if text.strip() or text == " ":
					run = paragraph.add_run(text)
					run.bold, run.italic = bold or None, italic or None
			elif isinstance(child, Tag):
				if child.name == "br":
					paragraph.add_run().add_break()
				elif child.name in ("ul", "ol"):
					self.list(child)
				else:
					self.inline(
						paragraph,
						child,
						bold=bold or child.name in ("strong", "b"),
						italic=italic or child.name in ("em", "i"),
					)

	def list(self, node):
		style = "List Bullet" if node.name == "ul" else "List Number"
		for li in node.find_all("li", recursive=False):
			self.inline(self.document.add_paragraph(style=style), li)

	def table(self, node):
		rows = node.find_all("tr")
		if not rows:
			return
		cols = max(len(r.find_all(["td", "th"], recursive=False)) for r in rows)
		table = self.document.add_table(rows=len(rows), cols=cols)
		for r, tr in enumerate(rows):
			for c, cell in enumerate(tr.find_all(["td", "th"], recursive=False)):
				target = table.cell(r, c)
				target.paragraphs[0].text = ""
				blocks = cell.find_all(["p", "div"], recursive=False)
				if not blocks:
					self.inline(target.paragraphs[0], cell, bold=cell.name == "th")
					continue
				for i, block in enumerate(blocks):
					paragraph = target.paragraphs[0] if i == 0 else target.add_paragraph()
					self.inline(paragraph, block)
