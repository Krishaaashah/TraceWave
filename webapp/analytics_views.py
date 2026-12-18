"""Interactive views over TraceWave's saved aggregates and local Parquet files."""
from __future__ import annotations

import csv
import json
import re
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path


def daily_rows(outputs: Path) -> list[dict]:
    with (outputs / "cadence-daily-metrics.csv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def health(outputs: Path, start: str = "", end: str = "") -> dict:
    rows = daily_rows(outputs)
    rows = [r for r in rows if (not start or r["date"] >= start) and (not end or r["date"] <= end)]
    total = sum(int(r["total_events"]) for r in rows)
    drops = sum(int(r["drop_labeled_events"]) for r in rows)
    days = sorted(rows, key=lambda r: r["date"])
    peak = max((r for r in days if int(r["total_events"]) > 0),
               key=lambda r: float(r["drop_labeled_share_within_release"]), default=None)
    return {"days": days, "events": total, "drops": drops,
            "share": drops / total if total else None,
            "peak": peak, "note": "Shares describe this drop-enriched release only."}


def investigate(root: Path, day: str, outcome: str, rat: str, handover: str,
                offset: int = 0, limit: int = 50) -> dict:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
        raise ValueError("Choose a date in YYYY-MM-DD format.")
    datetime.strptime(day, "%Y-%m-%d")
    if outcome not in {"", "drop", "normal"} or handover not in {"", "yes", "no"}:
        raise ValueError("Choose valid filters.")
    if rat and not rat.isdigit():
        raise ValueError("RAT must be a numeric code.")
    if offset < 0 or offset > 100_000_000:
        raise ValueError("Invalid page offset.")
    limit = max(1, min(limit, 100))
    files = sorted((root / ("date=" + day)).glob("*.parquet"))
    if not files:
        raise FileNotFoundError("No Parquet files found for the selected date.")
    import pyarrow.compute as pc
    import pyarrow.parquet as pq

    columns = ["hour_of_day", "initialRAT", "activeRAT", "disconnectRAT", "rsrp", "rsrq",
               "rat_handover", "is_drop", "band"]
    result, skipped, scanned = [], 0, 0
    budget = 100_000
    next_offset = None
    for path in files:
        pf = pq.ParquetFile(path)
        for batch in pf.iter_batches(batch_size=4096, columns=columns):
            if skipped + batch.num_rows <= offset:
                skipped += batch.num_rows
                continue
            start = max(0, offset - skipped)
            batch = batch.slice(start)
            if scanned + batch.num_rows > budget:
                batch = batch.slice(0, budget - scanned)
            if not batch.num_rows:
                next_offset = offset + scanned
                break
            table = batch
            mask = None
            for col, val in [("is_drop", None if not outcome else outcome == "drop"),
                             ("disconnectRAT", int(rat) if rat else None),
                             ("rat_handover", None if not handover else handover == "yes")]:
                if val is not None:
                    condition = pc.equal(table.column(col), val)
                    mask = condition if mask is None else pc.and_(mask, condition)
            # Preserve the physical row position for continuation without losing matches.
            positions = pc.indices_nonzero(pc.fill_null(mask, False)).to_pylist() if mask is not None else list(range(table.num_rows))
            remaining = limit - len(result)
            chosen = positions[:remaining]
            if chosen:
                result.extend(table.take(chosen).to_pylist())
            scanned += (chosen[-1] + 1) if len(chosen) == remaining else table.num_rows
            if len(result) == limit or scanned >= budget:
                next_offset = offset + scanned
                break
            skipped += start + table.num_rows
        if next_offset is not None:
            break
    total = sum(pq.ParquetFile(p).metadata.num_rows for p in files)
    if next_offset is not None and next_offset >= total:
        next_offset = None
    return {"rows": result, "scanned": scanned, "offset": offset, "next_offset": next_offset,
            "total_rows_in_day": total, "date": day}


def answer(outputs: Path, question: str, use_ai: bool) -> dict:
    question = question.strip()
    if not question or len(question) > 500:
        raise ValueError("Enter a question of up to 500 characters.")
    summary = json.loads((outputs / "cadence-c-summary.json").read_text(encoding="utf-8"))
    a = summary["analysis"]
    h = health(outputs)
    q = question.lower()
    if any(w in q for w in ("signal", "rsrp", "rsrq")):
        means = a.get("signal_means", {})
        d, n = means.get("drop_labeled", {}), means.get("non_drop", {})
        text = (f"Mean RSRP is {d.get('rsrp_mean_dbm', '—')} dBm for drop-labelled records and "
                f"{n.get('rsrp_mean_dbm', '—')} dBm for non-drops. Lower RSRP indicates weaker received signal. "
                "This association does not establish cause.")
        evidence = {k: a.get(k) for k in a if "rsrp" in k.lower() or "rsrq" in k.lower() or "signal" in k.lower()}
    elif any(w in q for w in ("handover", "handoff")):
        evidence = a.get("by_handover", {})
        shares = {k: v["drop_labeled"] / (v["drop_labeled"] + v["non_drop"])
                  for k, v in evidence.items() if v["drop_labeled"] + v["non_drop"]}
        text = ("Drop-labelled shares within each handover group are " +
                ", ".join(f"{k}: {v:.2%}" for k, v in shares.items()) +
                ". These describe the released sample and do not establish cause.")
    elif any(w in q for w in ("rat", "technology")):
        evidence = a.get("by_disconnect_rat", [])
        text = "The summary groups records by disconnect RAT code. Compare the drop-labeled count with the total for each code. Codes alone do not identify a root cause."
    elif any(w in q for w in ("day", "date", "trend", "peak", "anomal")):
        evidence = {"peak": h["peak"], "date_count": len(h["days"])}
        text = ("The highest daily drop-labeled share in the saved data is "
                f"{float(h['peak']['drop_labeled_share_within_release']):.2%} on {h['peak']['date']}. "
                "Small daily volumes can make this percentage unstable.") if h["peak"] else "No daily data is available."
    else:
        evidence = {"events": h["events"], "drops": h["drops"], "share": h["share"]}
        text = (f"The saved release contains {h['events']:,} records and {h['drops']:,} drop-labeled records "
                f"({h['share']:.2%} within the release). This is not a production drop rate.")
    if use_ai:
        from ai_tools.gemini_client import generate_json, GeminiError
        schema = {"type": "object", "properties": {"answer": {"type": "string"}},
                  "required": ["answer"]}
        try:
            _, result = generate_json(
                "Answer the user's telecom analytics question using only the aggregate evidence. "
                "State uncertainty and the drop-enriched sampling limitation. Return JSON.",
                {"question": question, "summary": summary, "daily_peak": h["peak"]},
                schema, max_output_tokens=1024)
            result = result["content"]
            if not isinstance(result.get("answer"), str) or not result["answer"].strip():
                raise GeminiError("Gemini returned an empty answer.")
            return {"answer": result["answer"], "source": "Gemini · aggregate evidence"}
        except GeminiError as exc:
            return {"answer": text, "source": "Local summary", "warning": str(exc)}
    return {"answer": text, "source": "Local summary", "evidence": evidence}


REPORT_FILES = {"analytics": "cadence-analytics-report.md", "gemini": "cadence-gemini-report.md"}


def save_snapshot(outputs: Path) -> dict:
    history = outputs / "report-history"
    history.mkdir(exist_ok=True)
    ident = uuid.uuid4().hex
    folder = history / ident
    folder.mkdir()
    files = []
    for kind, name in REPORT_FILES.items():
        if (outputs / name).is_file():
            shutil.copy2(outputs / name, folder / name)
            files.append(kind)
    if not files:
        folder.rmdir()
        raise FileNotFoundError("No analytics reports are available to save.")
    meta = {"id": ident, "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "reports": files}
    (folder / "metadata.json").write_text(json.dumps(meta), encoding="utf-8")
    return meta


def history_list(outputs: Path) -> list[dict]:
    items = []
    for path in (outputs / "report-history").glob("*/metadata.json"):
        try:
            items.append(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            continue
    return sorted(items, key=lambda x: x["created_at"], reverse=True)


def snapshot_report(outputs: Path, ident: str, kind: str) -> str:
    if not re.fullmatch(r"[0-9a-f]{32}", ident) or kind not in REPORT_FILES:
        raise ValueError("Unknown report.")
    return (outputs / "report-history" / ident / REPORT_FILES[kind]).read_text(encoding="utf-8")
