# Gemini-Assisted CaDENCE Analytics and Investigation Report

**Model:** `gemini-3.6-flash`  
**Generated:** 2026-12-17T11:43:45.865020+00:00  
**Root-cause status:** not confirmed from available evidence.

> Metrics were computed from the aggregate C-library summary. Only aggregate evidence was sent to Gemini; raw Parquet rows were not sent.

## Executive summary

Analysis of 125532358 records across 98 daily files (2024-03-09 to 2024-06-14) in a drop-enriched dataset reveals a descriptive within-release drop share of 17.45% (21901334 drop-labeled rows). Drop records exhibit lower signal levels, higher drop shares during handover events (20.84% vs 13.11%), and higher drop shares on disconnect RAT codes 18 (34.90%) and 20 (34.99%) compared to RAT code 13 (14.99%). Daily scan using Tukey 1.5xIQR identified 0 drop share or volume outliers. Because the dataset is drop-enriched and lacks independent counters, topology, cell identifiers, and maintenance logs, statistical associations cannot confirm root cause or indicate true production failure rates.

## Findings

### RSRP and RSRQ Signal Metrics Disparity

Drop-labeled records show lower average signal strength (RSRP mean -99.766 dBm vs -95.3421 dBm for non-drops, a difference of -4.4239 dB) and lower signal quality (RSRQ mean -12.7758 dB vs -12.0451 dB for non-drops, a difference of -0.7307 dB).

Evidence: `E2_signal_comparison`.

Caveat: Statistical correlation between lower signal levels and drop labels does not establish causation, and values reflect drop-enriched release statistics rather than population failure rates.

### Increased Drop Share During Handover Events

Records where handover flag is true exhibit a higher within-release drop share of 20.84% (0.20843) compared to 13.11% (0.13107) for records where handover flag is false.

Evidence: `E3_handover_groups`.

Caveat: Without topology maps, cell identifiers, or signaling traces, handover failure root causes cannot be confirmed.

### Variation in Within-Release Drop Share Across Disconnect RAT Codes

Disconnect RAT codes 18 and 20 show higher within-release drop shares (34.90% and 34.99% respectively) compared to RAT code 13, which has a drop share of 14.99%.

Evidence: `E4_disconnect_rat_groups`.

Caveat: Because the dataset is drop-enriched, these figures represent descriptive sample shares rather than population-wide network drop rates per RAT.

### Consistency Across Time Scope Without Daily Outliers

Across 98 scanned daily files from 2024-03-09 to 2024-06-14, Tukey 1.5xIQR daily scan detected 0 drop share outliers and 0 record volume outliers, with daily drop shares ranging between 0.0 and 0.2760.

Evidence: `E1_dataset_scope`, `E5_daily_scan`.

Caveat: The absence of temporal aggregate outliers does not rule out localized site-level failures or masking due to sampling enrichment.

## Investigation leads

- **Candidate (confidence: medium):** Handover signaling and execution failures Evidence: `E3_handover_groups`, `E2_signal_comparison`. Check: Cell/site identifiers, target cell signal measurements, topology maps, and independent handover success/failure counters would validate or reject handover execution issues.
- **Candidate (confidence: medium):** RAT-specific connection drop triggers Evidence: `E4_disconnect_rat_groups`. Check: Independent network performance counters per RAT code, device configuration logs, and RAT transition signaling metrics would validate or reject RAT-specific drop mechanisms.
- **Candidate (confidence: low):** RF coverage boundary drop contribution Evidence: `E2_signal_comparison`, `E1_dataset_scope`. Check: Site location topology, verified coverage maps, interference metrics, and un-sampled population baseline counters would validate or reject RF coverage degradation as a cause.

## Evidence limitations

The available data support descriptive comparisons only. No root cause or production incident can be confirmed without independent cell counters, topology, maintenance records, and verified incident labels. The drop-enriched sample is not representative of real-world drop rates.

## Evidence IDs

- `E1_dataset_scope`: `{"daily_files": 98, "date_end": "2024-06-14", "date_start": "2024-03-09", "drop_labeled_rows": 21901334, "rows": 125532358, "sampling_note": "Drop-enriched release; shares are descriptive within this release, not population drop rates.", "within_release_drop_labeled_share": 0.174468}`
- `E2_signal_comparison`: `{"drop_mean_rsrp_dbm": -99.766, "drop_mean_rsrq_db": -12.7758, "drop_minus_non_drop_rsrp_db": -4.4239, "drop_minus_non_drop_rsrq_db": -0.7307, "non_drop_mean_rsrp_dbm": -95.3421, "non_drop_mean_rsrq_db": -12.0451}`
- `E3_handover_groups`: `{"handover_false_drop_share": 0.13106637552967096, "handover_true_drop_share": 0.20843129920779896}`
- `E4_disconnect_rat_groups`: `[{"drop_labeled_count": 2891375, "drop_labeled_share": 0.3489752790746149, "non_drop_count": 5393954, "rat_code": 18}, {"drop_labeled_count": 16503711, "drop_labeled_share": 0.14991749987443825, "non_drop_count": 93581576, "rat_code": 13}, {"drop_labeled_count": 2506248, "drop_labeled_share": 0.34994949552776405, "non_drop_count": 4655494, "rat_code": 20}]`
- `E5_daily_scan`: `{"daily_drop_share_max": 0.2760309057391001, "daily_drop_share_min": 0.0, "days_scanned": 98, "drop_share_outlier_count": 0, "drop_share_outlier_dates": [], "record_volume_outlier_count": 0, "record_volume_outlier_dates": [], "rule": "Tukey 1.5xIQR, applied separately to daily within-release drop share and daily record volume"}`
