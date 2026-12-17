# CaDENCE Network Analytics Report

## Executive summary

The C library processed **125,532,358** call-disconnection records from CaDENCE release v1.4 across **98** daily Parquet files (2024-03-09 to 2024-06-14). There are **21,901,334** drop-labeled records (17.45% within this release). The release is drop-enriched, so this share is descriptive of the dataset and is **not** a real-world network drop rate.

Drop-labeled records have weaker mean signal than non-drop records: RSRP differs by **-4.42 dB** (-99.77 vs -95.34 dBm), and RSRQ differs by **-0.73 dB** (-12.78 vs -12.05 dB). These are associations, not proof of cause.

## Observed group comparisons

- Drop-labeled share for records marked with a RAT handover: **20.84%**; without a handover: **13.11%**.
- Drop-labeled share by disconnect RAT: RAT 20: 34.99%; RAT 18: 34.90%; RAT 13: 14.99%.
- Daily drop-share outlier dates under the stated rule: **none**.

## Daily anomaly scan

Daily sample shares and volumes were calculated from each Parquet partition. Outliers use Tukey's 1.5×IQR rule across the 98 daily files. Bounds: drop-share **-22.24% to 38.44%**; record volume **-2,755,455 to 4,839,456**.

- No daily drop-labeled-share outliers under the 1.5×IQR rule.
- No daily record-volume outliers under the 1.5×IQR rule.

The daily scan finds unusual patterns in this released sample. Because the dataset is enriched for drops and daily row volumes can reflect data collection, these flags are leads for investigation—not incident alerts or causal root-cause findings.

## Limitations and next investigation

This report uses labeled call records and radio measurements (RSRP/RSRQ), handover flags, and disconnect RAT codes. It does not include independent cell-level counters, topology, maintenance events, or ground-truth incident labels. Compare flagged dates against those sources before assigning a network cause. The report is generated deterministically from the C summary and daily Parquet data; no external AI model was invoked.

## Reproducibility

- C summary: `C:\Users\krisha\Desktop\incedo-project\network-ops-ai\outputs\cadence-c-summary.json`
- Daily metrics: `C:\Users\krisha\Desktop\incedo-project\network-ops-ai\outputs\cadence-daily-metrics.csv`
- Outlier rule: Tukey 1.5×IQR, applied separately to daily within-release drop share and daily record count.
