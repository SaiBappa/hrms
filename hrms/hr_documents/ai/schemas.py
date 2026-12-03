"""JSON schemas for structured outputs. Every object closes with additionalProperties: false."""


def _obj(properties: dict) -> dict:
	return {
		"type": "object",
		"properties": properties,
		"required": list(properties),
		"additionalProperties": False,
	}


STRINGS = {"type": "array", "items": {"type": "string"}}

JOB_DESCRIPTION = _obj(
	{
		"purpose": {"type": "string"},
		"responsibilities": {
			"type": "array",
			"items": _obj({"area": {"type": "string"}, "items": STRINGS}),
		},
		"kpis": STRINGS,
		"authority": STRINGS,
		"qualifications_required": STRINGS,
		"qualifications_preferred": STRINGS,
		"skills": STRINGS,
		"competencies": STRINGS,
		"working_conditions": STRINGS,
		"infosec_responsibilities": STRINGS,
		"levels": {
			"type": "array",
			"items": _obj(
				{
					"grade": {"type": "string"},
					"level_title": {"type": "string"},
					"extra_responsibilities": STRINGS,
					"extra_authority": STRINGS,
					"extra_requirements": STRINGS,
				}
			),
		},
		"notes_for_reviewer": {"type": "string"},
	}
)

POLICY = _obj(
	{
		"summary": {"type": "string"},
		"sections": {
			"type": "array",
			"items": _obj({"heading": {"type": "string"}, "paragraphs": STRINGS, "bullets": STRINGS}),
		},
		"iso_controls_covered": STRINGS,
		"notes_for_reviewer": {"type": "string"},
	}
)

CLAUSE = _obj(
	{
		"title": {"type": "string"},
		"body": {"type": "string"},
		"notes_for_reviewer": {"type": "string"},
	}
)
