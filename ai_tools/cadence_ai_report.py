"""Use Gemini to narrate aggregate-only CaDENCE findings and investigation leads."""

from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ai_tools.gemini_client import GeminiError, generate_json  # noqa: E402


SYSTEM = """You are a cautious telecom analytics reviewer. Use only the aggregate evidence supplied by the user. Do not invent metrics, dates, cells, incidents, or causes. The dataset is drop-enriched, so all shares are within-release descriptive shares, not production failure rates. Statistical association is not causation. Root cause is not confirmed because independent counters, topology, maintenance, and verified incident labels are absent. Return only the requested JSON object. Each finding must cite one or more supplied evidence IDs. Investigation leads must state what additional data would validate or reject them."""
REPORT_SCHEMA = {
    "type": "object",
    "properties": {
        "executive_summary": {"type": "string"},
        "findings": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "evidence_ids": {"type": "array", "items": {"type": "string"}},
                    "interpretation": {"type": "string"},
                    "caveat": {"type": "string"},
                },
                "required": ["title", "evidence_ids", "interpretation", "caveat"],
            },
        },
        "investigation_leads": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "candidate": {"type": "string"},
                    "evidence_ids": {"type": "array", "items": {"type": "string"}},
                    "confidence": {"type": "string", "enum": ["low", "medium", "high"]},
                    "data_to_check": {"type": "string"},
                },
                "required": ["candidate", "evidence_ids", "confidence", "data_to_check"],
            },
        },
    },
    "required": ["executive_summary", "findings", "investigation_leads"],
}


def q1_q3_outliers(rows: list[dict], key: str) -> list[dict]:
    if len(rows) < 4:
        return []
    values = [float(row[key]) for row in rows]
    quartiles = statistics.quantiles(values, n=4, method="inclusive")
    q1, q3 = quartiles[0], quartiles[2]
    spread = q3 - q1
    low, high = q1 - 1.5 * spread, q3 + 1.5 * spread
    return [row for row in rows if float(row[key]) < low or float(row[key]) > high]


def share(counts: dict) -> float:
    total = counts["drop_labeled"] + counts["non_drop"]
    return counts["drop_labeled"] / total if total else 0.0


def build_payload(summary: dict, daily_csv: Path) -> dict:
    dataset = summary["dataset"]
    analysis = summary["analysis"]
    with daily_csv.open(newline="", encoding="utf-8") as handle:
        days = list(csv.DictReader(handle))
    for day in days:
        day["total_events"] = int(day["total_events"])
        day["drop_labeled_share_within_release"] = float(day["drop_labeled_share_within_release"])
    share_outliers = q1_q3_outliers(days, "drop_labeled_share_within_release")
    volume_outliers = q1_q3_outliers(days, "total_events")

    drop_mean = analysis["signal_means"]["drop_labeled"]
    non_drop_mean = analysis["signal_means"]["non_drop"]
    handover = analysis["by_handover"]
    rat_groups = []
    for row in analysis["by_disconnect_rat"]:
        rat_groups.append({
            "rat_code": row["disconnect_rat"],
            "drop_labeled_share": share(row),
            "drop_labeled_count": row["drop_labeled"],
            "non_drop_count": row["non_drop"],
        })
    total = analysis["total_events"]
    evidence = {
        "E1_dataset_scope": {
            "date_start": dataset["date_start"],
            "date_end": dataset["date_end"],
            "daily_files": dataset["parquet_files"],
            "rows": total,
            "drop_labeled_rows": analysis["drop_labeled_events"],
            "within_release_drop_labeled_share": analysis["drop_labeled_share_within_release"],
            "sampling_note": dataset["sampling_note"],
        },
        "E2_signal_comparison": {
            "drop_mean_rsrp_dbm": drop_mean["rsrp_mean_dbm"],
            "non_drop_mean_rsrp_dbm": non_drop_mean["rsrp_mean_dbm"],
            "drop_minus_non_drop_rsrp_db": round(drop_mean["rsrp_mean_dbm"] - non_drop_mean["rsrp_mean_dbm"], 4),
            "drop_mean_rsrq_db": drop_mean["rsrq_mean_db"],
            "non_drop_mean_rsrq_db": non_drop_mean["rsrq_mean_db"],
            "drop_minus_non_drop_rsrq_db": round(drop_mean["rsrq_mean_db"] - non_drop_mean["rsrq_mean_db"], 4),
        },
        "E3_handover_groups": {
            "handover_true_drop_share": share(handover["true"]),
            "handover_false_drop_share": share(handover["false"]),
        },
        "E4_disconnect_rat_groups": rat_groups,
        "E5_daily_scan": {
            "rule": "Tukey 1.5xIQR, applied separately to daily within-release drop share and daily record volume",
            "days_scanned": len(days),
            "drop_share_outlier_count": len(share_outliers),
            "drop_share_outlier_dates": [row["date"] for row in share_outliers],
            "record_volume_outlier_count": len(volume_outliers),
            "record_volume_outlier_dates": [row["date"] for row in volume_outliers],
            "daily_drop_share_min": min(row["drop_labeled_share_within_release"] for row in days),
            "daily_drop_share_max": max(row["drop_labeled_share_within_release"] for row in days),
        },
    }
    return {
        "evidence": evidence,
        "available_fields": ["drop label", "RSRP", "RSRQ", "handover flag", "disconnect RAT", "date partition"],
        "missing_for_confirmed_root_cause": ["cell/site identifiers", "independent network counters", "topology", "maintenance records", "verified incident labels"],
    }


def render(ai: dict, model: str, evidence: dict) -> str:
    valid_ids = set(evidence)
    findings = ai.get("findings", [])
    leads = ai.get("investigation_leads", [])
    if not isinstance(ai.get("executive_summary"), str) or not isinstance(findings, list) or not isinstance(leads, list):
        raise GeminiError("Gemini response did not match the report structure; no report was written.")

    lines = [
        "# Gemini-Assisted CaDENCE Analytics and Investigation Report", "",
        f"**Model:** `{model}`  ",
        f"**Generated:** {datetime.now(timezone.utc).isoformat()}  ",
        "**Root-cause status:** not confirmed from available evidence.", "",
        "> Metrics were computed from the aggregate C-library summary. Only aggregate evidence was sent to Gemini; raw Parquet rows were not sent.", "",
        "## Executive summary", "", ai["executive_summary"].strip(), "", "## Findings", "",
    ]
    for item in findings[:8]:
        if not isinstance(item, dict):
            continue
        references = item.get("evidence_ids", [])
        if not isinstance(references, list) or not set(references).issubset(valid_ids):
            raise GeminiError("Gemini cited an unknown evidence ID; no report was written.")
        title = str(item.get("title", "Observed pattern")).strip()
        interpretation = str(item.get("interpretation", "")).strip()
        caveat = str(item.get("caveat", "")).strip()
        refs = ", ".join(f"`{ref}`" for ref in references)
        lines.extend([f"### {title}", "", interpretation, "", f"Evidence: {refs or 'none supplied'}.", "", f"Caveat: {caveat or 'Interpret as descriptive, not causal.'}", ""])

    lines.extend(["## Investigation leads", ""])
    for item in leads[:8]:
        if not isinstance(item, dict):
            continue
        hypothesis = str(item.get("candidate", "Review this segment")).strip()
        refs = item.get("evidence_ids", [])
        if not isinstance(refs, list) or not set(refs).issubset(valid_ids):
            raise GeminiError("Gemini cited an unknown evidence ID; no report was written.")
        evidence_text = ", ".join(f"`{ref}`" for ref in refs) or "no evidence ID supplied"
        next_data = str(item.get("data_to_check", "")).strip()
        confidence = str(item.get("confidence", "low")).lower()
        if confidence not in {"low", "medium", "high"}:
            confidence = "low"
        lines.extend([f"- **Candidate (confidence: {confidence}):** {hypothesis} Evidence: {evidence_text}. Check: {next_data}"])

    lines.extend([
        "", "## Evidence limitations", "",
        "The available data support descriptive comparisons only. No root cause or production incident can be confirmed without independent cell counters, topology, maintenance records, and verified incident labels. The drop-enriched sample is not representative of real-world drop rates.", "",
        "## Evidence IDs", "",
    ])
    for key, value in evidence.items():
        lines.append(f"- `{key}`: `{json.dumps(value, ensure_ascii=False, sort_keys=True)}`")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--summary", type=Path, default=Path("outputs/cadence-c-summary.json"))
    parser.add_argument("--daily-csv", type=Path, default=Path("outputs/cadence-daily-metrics.csv"))
    parser.add_argument("--output", type=Path, default=Path("outputs/cadence-gemini-report.md"))
    parser.add_argument("--json-output", type=Path, default=Path("outputs/cadence-gemini-analysis.json"))
    args = parser.parse_args()
    summary = json.loads(args.summary.read_text(encoding="utf-8"))
    payload = build_payload(summary, args.daily_csv)
    system = SYSTEM + " Return JSON with keys: executive_summary (string), findings (array of objects with title, evidence_ids, interpretation, caveat), investigation_leads (array of objects with candidate, evidence_ids, confidence, data_to_check)."
    try:
        model, result = generate_json(system, payload, REPORT_SCHEMA)
    except GeminiError as exc:
        parser.error(str(exc))
    ai = result["content"]
    report = render(ai, model, payload["evidence"])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.json_output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8")
    args.json_output.write_text(json.dumps({"model": model, **ai}, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote Gemini-assisted report to {args.output}")
    print(f"Wrote structured analysis to {args.json_output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
