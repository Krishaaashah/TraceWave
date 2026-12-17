"""Opt-in, metadata-only Gemini triage for local DevSecOps findings."""

from __future__ import annotations

from ai_tools.gemini_client import generate_json


SYSTEM = """Triage local static-analysis findings. You are advisory only: do not claim a match is a confirmed vulnerability, do not invent exploitability, and do not suggest executing commands or auto-applying changes. Refer only to finding IDs in the input. Prioritize based on severity and available metadata. Return one JSON object with a concise summary and one item per finding containing id, priority (critical/high/medium/low/info), rationale, and a safe next review step."""
TRIAGE_SCHEMA = {
    "type": "object",
    "properties": {
        "summary": {"type": "string"},
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "priority": {"type": "string", "enum": ["critical", "high", "medium", "low", "info"]},
                    "rationale": {"type": "string"},
                    "next_review_step": {"type": "string"},
                },
                "required": ["id", "priority", "rationale", "next_review_step"],
            },
        },
    },
    "required": ["summary", "items"],
}


def triage(findings: list[dict]) -> dict:
    if not findings:
        return {"status": "skipped_no_findings", "summary": "No findings were available to triage.", "items": []}
    safe_findings = [
        {key: finding[key] for key in ("id", "severity", "title", "file", "line")}
        for finding in findings
    ]
    model, result = generate_json(
        SYSTEM + " Return JSON with keys summary (string) and items (array of id, priority, rationale, next_review_step).",
        {"findings": safe_findings},
        TRIAGE_SCHEMA,
    )
    content = result["content"]
    items = content.get("items")
    if not isinstance(content.get("summary"), str) or not isinstance(items, list):
        raise ValueError("Gemini security triage response had an invalid structure.")
    known_ids = {finding["id"] for finding in findings}
    for item in items:
        if not isinstance(item, dict) or item.get("id") not in known_ids:
            raise ValueError("Gemini security triage referenced an unknown finding ID.")
        priority = str(item.get("priority", "info")).lower()
        if priority not in {"critical", "high", "medium", "low", "info"}:
            item["priority"] = "info"
    return {"status": "completed", "model": model, **content}
