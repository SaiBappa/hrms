"""AI first drafts of job descriptions, policies and contract clauses, using the Claude API.

Rules from the spec, enforced here:
- The model only drafts reusable documents. It never writes an employee's actual contract.
- Prompts carry company, industry, role, department, level, jurisdiction and HR's notes. Nothing from an
  Employee record is sent: `assert_no_personal_data` rejects a request whose inputs contain one.
- Drafts land on a Draft record with ai_generated = 1. A person approves them through the normal workflow.
- Every request is logged as an AI Draft Request with the prompt version, model and token use, and stops
  when the company's monthly token budget is used up.
"""

import json
import re
from dataclasses import dataclass, field
from html import escape

import frappe
from frappe import _
from frappe.utils import cint, cstr, get_first_day, now_datetime, strip_html, today

from hrms.hr_documents.ai import schemas

DEFAULT_MODEL = "claude-opus-5-5"
FALLBACK_BETA = "server-side-fallback-2026-07-01"
# Models that accept server-side refusal fallbacks with fallbacks="default".
FALLBACK_MODELS = (
	"claude-opus-5-5",
	"claude-opus-5",
	"claude-sonnet-5-5",
	"claude-fable-5-1",
	"claude-fable-5-2",
)
MAX_TOKENS = 32000
MAX_RESEARCH_TURNS = 5

DISCLAIMER = _("Generated draft. Have it reviewed by a qualified Maldivian employment lawyer before use.")

# Employee fields whose values must never reach the model.
PERSONAL_FIELDS = (
	"employee_name",
	"user_id",
	"personal_email",
	"company_email",
	"prefered_email",
	"cell_number",
	"passport_number",
	"work_permit_number",
	"visa_number",
	"bank_ac_no",
	"iban",
)

# Names a clause body may use; they match contracts.render.get_context.
CLAUSE_ROOTS = {
	"doc",
	"employee",
	"company",
	"jurisdiction",
	"settings",
	"department_name",
	"money",
	"date",
	"words",
	"_",
}


@dataclass
class Usage:
	input_tokens: int = 0
	output_tokens: int = 0
	web_searches: int = 0
	served_by: set = field(default_factory=set)

	def add(self, response) -> None:
		u = response.usage
		self.input_tokens += (
			cint(u.input_tokens)
			+ cint(getattr(u, "cache_creation_input_tokens", 0))
			+ cint(getattr(u, "cache_read_input_tokens", 0))
		)
		self.output_tokens += cint(u.output_tokens)
		server = getattr(u, "server_tool_use", None)
		if server is not None:
			self.web_searches += cint(getattr(server, "web_search_requests", 0))
		if getattr(response, "model", None):
			self.served_by.add(response.model)

	@property
	def total(self) -> int:
		return self.input_tokens + self.output_tokens


class DraftError(Exception):
	"""A failure worth showing to HR as it is."""


# ---------------------------------------------------------------------- what each document type needs


@dataclass
class Kind:
	prompt: str
	version: str
	schema: dict
	editable_states: tuple
	effort: str
	research: bool


KINDS = {
	"Job Description": Kind("job_description", "v1", schemas.JOB_DESCRIPTION, ("Draft",), "high", False),
	"HR Policy": Kind("policy", "v1", schemas.POLICY, ("Draft", "Under Review"), "high", True),
	"Contract Clause": Kind("clause", "v1", schemas.CLAUSE, ("Draft",), "high", True),
}
RESEARCH_PROMPT = ("research", "v1")


def load_prompt(name: str, version: str) -> str:
	with open(frappe.get_app_path("hrms", "hr_documents", "ai", "prompts", f"{name}.{version}.md")) as f:
		return f.read()


# ---------------------------------------------------------------------- requesting a draft


@frappe.whitelist(methods=["POST"])
def request_draft(
	doctype: str, name: str, notes: str | None = None, grades: list[str] | str | None = None
) -> str:
	"""Queue an AI draft for a Draft document. The result is written onto the document when it is ready."""
	if doctype not in KINDS:
		frappe.throw(_("AI drafting is not available for {0}.").format(doctype))
	kind = KINDS[doctype]
	doc = frappe.get_doc(doctype, name)
	doc.check_permission("write")
	if doc.status not in kind.editable_states:
		frappe.throw(
			_("AI can only draft a {0} in status {1}.").format(_(doctype), " / ".join(kind.editable_states))
		)
	if isinstance(grades, str):
		grades = (
			json.loads(grades)
			if grades.startswith("[")
			else [g.strip() for g in grades.split(",") if g.strip()]
		)

	company = company_of(doc)
	settings = get_ai_settings(company)
	check_budget(company, settings)

	inputs = build_inputs(doc, settings, notes=cstr(notes).strip(), grades=grades or [])
	assert_no_personal_data(company, json.dumps(inputs, ensure_ascii=False))

	if frappe.db.exists(
		"AI Draft Request",
		{"target_doctype": doctype, "target_name": name, "status": ("in", ("Queued", "Running"))},
	):
		frappe.throw(_("A draft for this document is already being written. Wait for it to finish."))

	request = frappe.get_doc(
		{
			"doctype": "AI Draft Request",
			"company": company,
			"target_doctype": doctype,
			"target_name": name,
			"status": "Queued",
			"requested_by": frappe.session.user,
			"prompt_name": kind.prompt,
			"prompt_version": kind.version,
			"model": settings.ai_model or DEFAULT_MODEL,
			"inputs_json": json.dumps(inputs, indent=1, ensure_ascii=False),
		}
	).insert(ignore_permissions=True)

	frappe.enqueue(
		"hrms.hr_documents.ai.drafting.run_request",
		queue="long",
		timeout=1800,
		request=request.name,
		enqueue_after_commit=True,
		now=frappe.flags.in_test,
	)
	return request.name


def company_of(doc) -> str:
	if doc.get("company"):
		return doc.company
	# Contract Clause is shared across companies: bill the user's default company.
	company = frappe.defaults.get_user_default("Company") or frappe.db.get_single_value(
		"Global Defaults", "default_company"
	)
	if not company or not frappe.db.exists("HR Document Settings", company):
		company = frappe.db.get_value("HR Document Settings", {"ai_enabled": 1}, "name")
	if not company:
		frappe.throw(_("Turn on AI Drafting in HR Document Settings first."))
	return company


def get_ai_settings(company: str):
	if not frappe.db.exists("HR Document Settings", company):
		frappe.throw(_("Create HR Document Settings for {0} first.").format(company))
	settings = frappe.get_doc("HR Document Settings", company)
	if not settings.ai_enabled:
		frappe.throw(
			_("AI drafting is turned off for {0}. Turn it on in HR Document Settings.").format(company),
			title=_("AI Drafting Off"),
		)
	if not settings.get_password("ai_api_key", raise_exception=False):
		frappe.throw(
			_("Add an Anthropic API key in HR Document Settings for {0}.").format(company),
			title=_("API Key Missing"),
		)
	return settings


def tokens_used_this_month(company: str) -> int:
	row = frappe.get_all(
		"AI Draft Request",
		filters={"company": company, "creation": (">=", get_first_day(today()))},
		fields=["sum(tokens_used) as total"],
	)
	return cint(row[0].total) if row else 0


def check_budget(company: str, settings) -> None:
	budget = cint(settings.ai_monthly_token_budget)
	if budget and tokens_used_this_month(company) >= budget:
		frappe.throw(
			_(
				"{0} has used its AI budget of {1} tokens for this month. Raise the budget in HR Document Settings or wait until next month."
			).format(company, frappe.format(budget, {"fieldtype": "Int"})),
			title=_("AI Budget Reached"),
		)


def assert_no_personal_data(company: str, text: str) -> None:
	"""Reject inputs that contain a value from an Employee record of the company (IDs, names, contacts, documents)."""
	haystack = text.lower()
	meta = frappe.get_meta("Employee")
	fields = ["name", *[f for f in PERSONAL_FIELDS if meta.has_field(f)]]
	for row in frappe.get_all("Employee", filters={"company": company}, fields=fields):
		for f in fields:
			value = cstr(row.get(f)).strip().lower()
			# Single first names ("Mohamed") are too common to flag; full names, IDs and numbers are not.
			if len(value) < 4 or (f == "employee_name" and " " not in value):
				continue
			if re.search(rf"(?<![\w]){re.escape(value)}(?![\w])", haystack):
				label = _("employee ID") if f == "name" else meta.get_label(f)
				frappe.throw(
					_(
						"The request contains an {0} from an employee record. Remove personal details from your notes; AI drafts never use employee data."
					).format(label.lower()),
					title=_("Personal Data in Request"),
				)


# ---------------------------------------------------------------------- inputs per document type


def _company_profile(company: str, settings) -> dict:
	active = frappe.db.count("Employee", {"company": company, "status": "Active"})
	size = next(
		(
			label
			for limit, label in ((10, "1-10"), (50, "11-50"), (200, "51-200"), (1000, "201-1000"))
			if active <= limit
		),
		"over 1000",
	)
	return {
		"company": company,
		"country": frappe.db.get_value("Company", company, "country") or "",
		"industry": settings.ai_industry or "",
		"company_size": f"{size} employees",
		"house_style": settings.ai_style_notes or "",
	}


def _department_name(department: str | None) -> str:
	return frappe.db.get_value("Department", department, "department_name") if department else ""


def build_inputs(doc, settings, notes: str, grades: list[str]) -> dict:
	profile = _company_profile(settings.company, settings)
	if doc.doctype == "Job Description":
		from hrms.hr_documents.doctype.job_description.job_description import designation_skills

		return {
			**profile,
			"designation": doc.designation,
			"department": _department_name(doc.department),
			"reports_to": doc.reports_to or "",
			"direct_reports": [r.strip() for r in cstr(doc.direct_reports).splitlines() if r.strip()],
			"location": doc.location or "",
			"employment_category": doc.employment_category or "",
			"grades": grades or [r.employee_grade for r in doc.levels],
			"existing_skills": designation_skills(doc.designation),
			"hr_notes": notes,
		}
	if doc.doctype == "HR Policy":
		scope = [
			r.applies_to
			if r.applies_to in ("All",)
			else _department_name(r.department) or r.designation or r.role
			for r in doc.applies_to
		]
		return {
			**profile,
			"policy_title": doc.title,
			"policy_code": doc.policy_code,
			"category": doc.category,
			"in_scope": ["All staff"] if "All" in scope or not scope else scope,
			"iso_controls": [{"code": r.control_code, "title": r.control_title} for r in doc.iso_controls],
			"current_text": _plain(doc.body),
			"hr_notes": notes,
		}
	if doc.doctype == "Contract Clause":
		jurisdiction = frappe.get_cached_doc("Jurisdiction", doc.jurisdiction) if doc.jurisdiction else None
		return {
			**profile,
			"clause_code": doc.clause_code,
			"clause_title": doc.title,
			"jurisdiction": jurisdiction.name if jurisdiction else "",
			"law": jurisdiction.law_name if jurisdiction else "",
			"residency": doc.residency or "Both",
			"placeholders": clause_placeholders(),
			"current_text": cstr(doc.body),
			"hr_notes": notes,
		}
	raise DraftError(f"Unsupported document type {doc.doctype}")


def _plain(html: str | None) -> str:
	"""Policy text without markup, to keep the prompt short."""
	text = re.sub(r"</(p|li|h\d)>", "\n", cstr(html))
	return re.sub(r"\n{3,}", "\n\n", strip_html(text)).strip()


def clause_placeholders() -> list[str]:
	skip = {"Section Break", "Column Break", "Tab Break", "Table", "HTML", "Button", "Attach"}
	fields = [
		f"{{{{ doc.{f.fieldname} }}}}"
		for f in frappe.get_meta("Employee Contract").fields
		if f.fieldtype not in skip and f.fieldname not in ("contract_body", "naming_series")
	]
	return [
		*fields,
		"{{ employee.employee_name }}",
		"{{ company.company_name }}",
		"{{ jurisdiction.law_name }}",
		"{{ settings.signatory_name }}",
		"{{ settings.signatory_title }}",
		"{{ department_name }}",
		"{{ money(doc.basic_salary) }} formats an amount with the contract currency",
		"{{ date(doc.start_date) }} formats a date as 1 January 2027",
		"{{ words(doc.basic_salary) }} spells out an amount",
		"{% if doc.has_probation %}...{% endif %}, {% for a in doc.allowances %}{{ a.component }}{% endfor %}",
	]


# ---------------------------------------------------------------------- calling Claude


def call_model(settings, kind: Kind, inputs: dict, usage: Usage) -> tuple[dict, list[dict]]:
	"""Research (optional) then draft. Returns the parsed draft and the sources the research used."""
	import anthropic

	client = anthropic.Anthropic(api_key=settings.get_password("ai_api_key"), max_retries=3, timeout=900.0)
	model = settings.ai_model or DEFAULT_MODEL
	request = json.dumps(inputs, indent=1, ensure_ascii=False)

	sources: list[dict] = []
	prompt = f"<request>\n{request}\n</request>\n\nWrite the draft."
	try:
		if kind.research and settings.ai_web_research:
			notes, sources = _research(client, model, request, usage)
			if notes:
				prompt = (
					f"<request>\n{request}\n</request>\n\n<research_notes>\n{notes}\n</research_notes>\n\n"
					"Write the draft."
				)

		response = _stream(
			client,
			model,
			system=load_prompt(kind.prompt, kind.version),
			messages=[{"role": "user", "content": prompt}],
			output_config={
				"effort": kind.effort,
				"format": {"type": "json_schema", "schema": kind.schema},
			},
		)
	except anthropic.AuthenticationError:
		raise DraftError(_("The Anthropic API key was rejected. Check it in HR Document Settings."))
	except anthropic.PermissionDeniedError:
		raise DraftError(_("The Anthropic API key is not allowed to use model {0}.").format(model))
	except anthropic.NotFoundError:
		raise DraftError(_("Model {0} was not found. Check the model in HR Document Settings.").format(model))
	except anthropic.RateLimitError:
		raise DraftError(_("The Anthropic API is rate limiting this key. Try again in a few minutes."))
	except anthropic.BadRequestError as e:
		raise DraftError(_("The Anthropic API rejected the request: {0}").format(e.message))
	except anthropic.APIStatusError as e:
		raise DraftError(
			_("The Anthropic API returned an error ({0}). Try again later.").format(e.status_code)
		)
	except anthropic.APIConnectionError:
		raise DraftError(_("Could not reach the Anthropic API. Check the server's internet connection."))

	usage.add(response)
	_check_stop(response)
	text = "".join(b.text for b in response.content if b.type == "text")
	try:
		return json.loads(text), sources
	except ValueError:
		raise DraftError(_("The model returned a draft that could not be read. Try again."))


def _stream(client, model: str, **kwargs):
	extra = {"betas": [FALLBACK_BETA], "fallbacks": "default"} if model in FALLBACK_MODELS else {}
	with client.beta.messages.stream(model=model, max_tokens=MAX_TOKENS, **extra, **kwargs) as stream:
		return stream.get_final_message()


def _research(client, model: str, request: str, usage: Usage) -> tuple[str, list[dict]]:
	messages = [{"role": "user", "content": f"<request>\n{request}\n</request>\n\nResearch this."}]
	texts: list[str] = []
	sources: dict[str, str] = {}
	for _turn in range(MAX_RESEARCH_TURNS):
		response = _stream(
			client,
			model,
			system=load_prompt(*RESEARCH_PROMPT),
			messages=messages,
			tools=[{"type": "web_search_20260209", "name": "web_search", "max_uses": 8}],
			output_config={"effort": "high"},
		)
		usage.add(response)
		for block in response.content:
			if block.type == "text":
				texts.append(block.text)
				for c in getattr(block, "citations", None) or []:
					if getattr(c, "url", None):
						sources.setdefault(c.url, getattr(c, "title", "") or c.url)
			elif block.type == "web_search_tool_result" and isinstance(block.content, list):
				for r in block.content:
					if getattr(r, "url", None):
						sources.setdefault(r.url, getattr(r, "title", "") or r.url)
		if response.stop_reason != "pause_turn":
			break
		# The server paused its search loop; send the turn back and it resumes.
		messages.append({"role": "assistant", "content": response.content})
	_check_stop(response)
	return "".join(texts).strip(), [{"url": u, "title": t} for u, t in sources.items()]


def _check_stop(response) -> None:
	if response.stop_reason == "refusal":
		details = getattr(response, "stop_details", None)
		category = getattr(details, "category", None) if details else None
		raise DraftError(
			_("The model declined to write this draft{0}. Rephrase your notes and try again.").format(
				f" ({category})" if category else ""
			)
		)
	if response.stop_reason == "max_tokens":
		raise DraftError(_("The draft was too long and was cut off. Narrow the request and try again."))


# ---------------------------------------------------------------------- running and applying


def run_request(request: str) -> None:
	req = frappe.get_doc("AI Draft Request", request)
	req.db_set({"status": "Running", "started_on": now_datetime()})
	if not frappe.flags.in_test:
		frappe.db.commit()  # so HR sees "Running" while the model works

	usage = Usage()
	kind = KINDS[req.target_doctype]
	data, sources, error = None, [], None
	frappe.db.savepoint("hrd_ai_apply")
	try:
		settings = frappe.get_doc("HR Document Settings", req.company)
		data, sources = call_model(settings, kind, json.loads(req.inputs_json), usage)
		target = frappe.get_doc(req.target_doctype, req.target_name)
		if target.status not in kind.editable_states:
			raise DraftError(
				_("{0} moved on to {1} while the draft was being written.").format(target.name, target.status)
			)
		apply_draft(target, data, sources, req.name)
	except DraftError as e:
		error = str(e)
	except frappe.ValidationError as e:
		error = cstr(e) or _("The draft could not be saved.")
	except Exception:
		error = _("Something went wrong while drafting. The error is in the Error Log.")
		frappe.log_error(
			f"AI draft {req.name} failed", reference_doctype="AI Draft Request", reference_name=req.name
		)
	if error:
		frappe.db.rollback(save_point="hrd_ai_apply")
		frappe.clear_last_message()

	req.db_set(
		{
			"status": "Failed" if error else "Applied",
			"error": error,
			"completed_on": now_datetime(),
			"output_json": json.dumps(data, indent=1, ensure_ascii=False) if data else None,
			"sources": "\n".join(f"{s['title']} - {s['url']}" for s in sources) or None,
			"input_tokens": usage.input_tokens,
			"output_tokens": usage.output_tokens,
			"tokens_used": usage.total,
			"web_searches": usage.web_searches,
			"served_by": ", ".join(sorted(usage.served_by)) or None,
		}
	)
	frappe.publish_realtime(
		"hr_documents_ai_draft",
		{
			"request": req.name,
			"doctype": req.target_doctype,
			"name": req.target_name,
			"status": "Failed" if error else "Applied",
			"error": error,
		},
		user=req.requested_by,
		after_commit=True,
	)


def _ul(items: list[str]) -> str:
	items = [i for i in items or [] if cstr(i).strip()]
	return "<ul>" + "".join(f"<li>{escape(i)}</li>" for i in items) + "</ul>" if items else ""


def _labelled(label: str, items: list[str]) -> str:
	body = _ul(items)
	return f"<p><strong>{escape(label)}</strong></p>{body}" if body else ""


def apply_draft(doc, data: dict, sources: list[dict], request: str) -> None:
	notes = cstr(data.get("notes_for_reviewer")).strip()
	source_text = "\n".join(f"{s['title']} - {s['url']}" for s in sources)

	if doc.doctype == "Job Description":
		doc.purpose = cstr(data["purpose"]).strip()
		doc.responsibilities = "".join(_labelled(g["area"], g["items"]) for g in data["responsibilities"])
		doc.kpis = _ul(data["kpis"])
		doc.authority = _ul(data["authority"])
		doc.qualifications = _labelled(_("Required"), data["qualifications_required"]) + _labelled(
			_("Preferred"), data["qualifications_preferred"]
		)
		doc.skills = _labelled(_("Skills"), data["skills"]) + _labelled(
			_("Competencies"), data["competencies"]
		)
		doc.working_conditions = _ul(data["working_conditions"])
		doc.infosec_responsibilities = _ul(data["infosec_responsibilities"])
		grades = {g.lower(): g for g in frappe.get_all("Employee Grade", pluck="name")}
		for level in data.get("levels") or []:
			grade = grades.get(cstr(level["grade"]).strip().lower())
			if not grade:
				continue
			row = next((r for r in doc.levels if r.employee_grade == grade), None) or doc.append(
				"levels", {"employee_grade": grade}
			)
			row.level_title = level["level_title"]
			row.extra_responsibilities = _ul(level["extra_responsibilities"])
			row.extra_authority = "\n".join(level["extra_authority"])
			row.extra_requirements = _ul(level["extra_requirements"])

	elif doc.doctype == "HR Policy":
		from hrms.hr_documents.setup.policy_pack import FOOTER_SECTIONS, _section

		parts = []
		for s in data["sections"]:
			paragraphs = "".join(f"<p>{escape(p)}</p>" for p in s["paragraphs"] if cstr(p).strip())
			parts.append(f"<h3>{escape(s['heading'])}</h3>{paragraphs}{_ul(s['bullets'])}")
		parts.extend(_section(heading, items) for heading, items in FOOTER_SECTIONS)
		doc.summary = cstr(data["summary"]).strip()
		doc.body = "".join(parts)
		listed = {r.control_code for r in doc.iso_controls}
		extra = [c for c in data.get("iso_controls_covered") or [] if c not in listed]
		if extra:
			notes = (notes + "\n" if notes else "") + _("The draft also mentions ISO controls {0}.").format(
				", ".join(extra)
			)
		doc.ai_sources = source_text
		notes = f"{notes}\n{DISCLAIMER}".strip()

	elif doc.doctype == "Contract Clause":
		body = cstr(data["body"]).strip()
		validate_clause_template(body)
		doc.title = cstr(data["title"]).strip() or doc.title
		doc.body = body
		doc.ai_sources = source_text
		notes = f"{notes}\n{DISCLAIMER}".strip()

	doc.ai_generated = 1
	doc.ai_draft_request = request
	doc.ai_notes = notes
	doc.save()


def validate_clause_template(body: str) -> None:
	"""A clause is a Jinja template: it must parse and may only use the contract's context."""
	from jinja2 import TemplateSyntaxError, meta

	try:
		ast = frappe.get_jenv().parse(body)
	except TemplateSyntaxError as e:
		raise DraftError(_("The drafted clause is not a valid template ({0}). Try again.").format(e.message))
	unknown = meta.find_undeclared_variables(ast) - CLAUSE_ROOTS
	if unknown:
		raise DraftError(
			_("The drafted clause uses unknown placeholders: {0}. Try again.").format(
				", ".join(sorted(unknown))
			)
		)


@frappe.whitelist()
def get_usage(company: str) -> dict:
	frappe.has_permission("HR Document Settings", "read", doc=company, throw=True)
	budget = cint(frappe.db.get_value("HR Document Settings", company, "ai_monthly_token_budget"))
	return {"used": tokens_used_this_month(company), "budget": budget}
