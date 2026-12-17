"""Create a reproducible analytics report from the C summary and CaDENCE days."""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq


def quantile(values: list[float], probability: float) -> float:
    ordered = sorted(values)
    position = (len(ordered) - 1) * probability
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return ordered[lower]
    fraction = position - lower
    return ordered[lower] * (1 - fraction) + ordered[upper] * fraction


def tukey_outliers(rows: list[dict], value_key: str) -> tuple[float, float, list[dict]]:
    values = [float(row[value_key]) for row in rows]
    q1, q3 = quantile(values, 0.25), quantile(values, 0.75)
    spread = q3 - q1
    low, high = q1 - 1.5 * spread, q3 + 1.5 * spread
    return low, high, [row for row in rows if row[value_key] < low or row[value_key] > high]


def summarize_day(path: Path, batch_size: int) -> dict:
    date = path.parent.name.removeprefix("date=")
    totals = {"total": 0, "drop": 0, "rsrp_drop_sum": 0.0, "rsrp_drop_count": 0,
              "rsrp_non_drop_sum": 0.0, "rsrp_non_drop_count": 0,
              "rsrq_drop_sum": 0.0, "rsrq_drop_count": 0,
              "rsrq_non_drop_sum": 0.0, "rsrq_non_drop_count": 0}
    parquet = pq.ParquetFile(path)
    for batch in parquet.iter_batches(
        batch_size=batch_size, columns=["is_drop", "rsrp", "rsrq"]
    ):
        drop = batch.column("is_drop").to_numpy(zero_copy_only=False).astype(bool, copy=False)
        totals["total"] += len(drop)
        totals["drop"] += int(np.count_nonzero(drop))
        for signal in ("rsrp", "rsrq"):
            column = batch.column(signal)
            valid = column.is_valid().to_numpy(zero_copy_only=False)
            values = column.fill_null(0).to_numpy(zero_copy_only=False).astype(np.float64, copy=False)
            for label, mask in (("drop", drop), ("non_drop", ~drop)):
                selected = valid & mask
                totals[f"{signal}_{label}_sum"] += float(values[selected].sum(dtype=np.float64))
                totals[f"{signal}_{label}_count"] += int(np.count_nonzero(selected))

    rate = totals["drop"] / totals["total"] if totals["total"] else 0.0
    row = {
        "date": date,
        "total_events": totals["total"],
        "drop_labeled_events": totals["drop"],
        "non_drop_events": totals["total"] - totals["drop"],
        "drop_labeled_share_within_release": rate,
    }
    for signal in ("rsrp", "rsrq"):
        for label in ("drop", "non_drop"):
            count = totals[f"{signal}_{label}_count"]
            row[f"{signal}_{label}_mean"] = (
                totals[f"{signal}_{label}_sum"] / count if count else None
            )
    return row


def pct(value: float) -> str:
    return f"{value * 100:.2f}%"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--summary", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--daily-csv", type=Path, required=True)
    parser.add_argument("--batch-size", type=int, default=262_144)
    args = parser.parse_args()
    if args.batch_size <= 0:
        raise ValueError("--batch-size must be positive")

    files = sorted(args.dataset.glob("date=*/*.parquet"))
    if not files:
        raise FileNotFoundError(f"No date-partitioned Parquet files found under {args.dataset}")
    summary = json.loads(args.summary.read_text(encoding="utf-8"))
    analysis = summary["analysis"]
    days = [summarize_day(path, args.batch_size) for path in files]
    row_low, row_high, row_outliers = tukey_outliers(days, "total_events")
    rate_low, rate_high, rate_outliers = tukey_outliers(days, "drop_labeled_share_within_release")

    args.daily_csv.parent.mkdir(parents=True, exist_ok=True)
    with args.daily_csv.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(days[0]))
        writer.writeheader()
        writer.writerows(days)

    total = analysis["total_events"]
    drop = analysis["drop_labeled_events"]
    means = analysis["signal_means"]
    rsrp_gap = means["drop_labeled"]["rsrp_mean_dbm"] - means["non_drop"]["rsrp_mean_dbm"]
    rsrq_gap = means["drop_labeled"]["rsrq_mean_db"] - means["non_drop"]["rsrq_mean_db"]
    handover = analysis["by_handover"]
    handover_rates = {
        label: counts["drop_labeled"] / (counts["drop_labeled"] + counts["non_drop"])
        for label, counts in handover.items()
    }
    rat_rates = []
    for group in analysis["by_disconnect_rat"]:
        denominator = group["drop_labeled"] + group["non_drop"]
        rat_rates.append((group["disconnect_rat"], group["drop_labeled"] / denominator))
    rat_rates.sort(key=lambda item: item[1], reverse=True)

    anomaly_lines = []
    if rate_outliers:
        for day in sorted(rate_outliers, key=lambda item: item["drop_labeled_share_within_release"], reverse=True):
            anomaly_lines.append(
                f"- **{day['date']}**: {pct(day['drop_labeled_share_within_release'])} drop-labeled share "
                f"({day['drop_labeled_events']:,} of {day['total_events']:,} records)."
            )
    else:
        anomaly_lines.append("- No daily drop-labeled-share outliers under the 1.5×IQR rule.")
    if row_outliers:
        for day in sorted(row_outliers, key=lambda item: item["total_events"], reverse=True):
            anomaly_lines.append(
                f"- **{day['date']}**: unusual record volume ({day['total_events']:,}); "
                "treat as a data-coverage signal, not proof of a network event."
            )
    else:
        anomaly_lines.append("- No daily record-volume outliers under the 1.5×IQR rule.")

    rat_text = "; ".join(f"RAT {code}: {pct(rate)}" for code, rate in rat_rates)
    outlier_days = ", ".join(day["date"] for day in rate_outliers) if rate_outliers else "none"
    report = f"""# CaDENCE Network Analytics Report

## Executive summary

The C library processed **{total:,}** call-disconnection records from {summary['dataset']['name']} across **{summary['dataset']['parquet_files']}** daily Parquet files ({summary['dataset']['date_start']} to {summary['dataset']['date_end']}). There are **{drop:,}** drop-labeled records ({pct(drop / total)} within this release). The release is drop-enriched, so this share is descriptive of the dataset and is **not** a real-world network drop rate.

Drop-labeled records have weaker mean signal than non-drop records: RSRP differs by **{rsrp_gap:.2f} dB** ({means['drop_labeled']['rsrp_mean_dbm']:.2f} vs {means['non_drop']['rsrp_mean_dbm']:.2f} dBm), and RSRQ differs by **{rsrq_gap:.2f} dB** ({means['drop_labeled']['rsrq_mean_db']:.2f} vs {means['non_drop']['rsrq_mean_db']:.2f} dB). These are associations, not proof of cause.

## Observed group comparisons

- Drop-labeled share for records marked with a RAT handover: **{pct(handover_rates['true'])}**; without a handover: **{pct(handover_rates['false'])}**.
- Drop-labeled share by disconnect RAT: {rat_text}.
- Daily drop-share outlier dates under the stated rule: **{outlier_days}**.

## Daily anomaly scan

Daily sample shares and volumes were calculated from each Parquet partition. Outliers use Tukey's 1.5×IQR rule across the 98 daily files. Bounds: drop-share **{pct(rate_low)} to {pct(rate_high)}**; record volume **{row_low:,.0f} to {row_high:,.0f}**.

{chr(10).join(anomaly_lines)}

The daily scan finds unusual patterns in this released sample. Because the dataset is enriched for drops and daily row volumes can reflect data collection, these flags are leads for investigation—not incident alerts or causal root-cause findings.

## Limitations and next investigation

This report uses labeled call records and radio measurements (RSRP/RSRQ), handover flags, and disconnect RAT codes. It does not include independent cell-level counters, topology, maintenance events, or ground-truth incident labels. Compare flagged dates against those sources before assigning a network cause. The report is generated deterministically from the C summary and daily Parquet data; no external AI model was invoked.

## Reproducibility

- C summary: `{args.summary}`
- Daily metrics: `{args.daily_csv}`
- Outlier rule: Tukey 1.5×IQR, applied separately to daily within-release drop share and daily record count.
"""
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(report, encoding="utf-8")
    print(f"Processed {len(days)} days; drop-share outliers: {len(rate_outliers)}; volume outliers: {len(row_outliers)}.")
    print(f"Wrote report to {args.report} and daily metrics to {args.daily_csv}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
