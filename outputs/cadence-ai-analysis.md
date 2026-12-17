# AI-Assisted CaDENCE Analysis

## Scope

This interpretation is based on the C library summary and daily metrics for CaDENCE release v1.4: 125,532,358 records across 98 daily files, from 2024-03-09 through 2024-06-14. The published release is drop-enriched. All shares below describe this release and must not be read as production-network failure rates.

## Findings

1. **Drop-labeled records have weaker average radio measurements.** Their mean RSRP is -99.766 dBm, compared with -95.3421 dBm for non-drop records, a 4.4239 dB difference. Mean RSRQ is -12.7758 dB versus -12.0451 dB, a 0.7307 dB difference. This is an association in the released records; it does not establish that radio conditions caused a drop.

2. **The handover flag separates groups in this sample.** The drop-labeled share is 20.84% among rows marked with a RAT handover and 13.11% among rows without that flag. The flag could reflect event context or selection effects, so the comparison alone cannot identify a handover failure.

3. **Drop-labeled share differs by disconnect RAT code.** It is 34.99% for RAT 20, 34.90% for RAT 18, and 14.99% for RAT 13. These values are within-release group shares and should be checked against each code's documented meaning before operational interpretation.

4. **The daily scan found no statistical outliers under the selected rule.** Neither daily drop-labeled share nor daily row volume exceeded the Tukey 1.5×IQR bounds. This only means the daily values were not outliers by that rule; it does not prove the network had no incidents.

## Investigation leads

- Compare weak-RSRP/weak-RSRQ events with non-drop events within the same cell, RAT, and time window.
- Break handover records down by source/target RAT, cell, and transition outcome if those fields are available.
- Join candidate dates and cells to independent counters, topology, maintenance, and incident records before assigning a cause.
- Validate the RAT-code mapping against the dataset documentation.

## Root-cause conclusion

**No root cause can be confirmed from the available fields.** The summary supports prioritizing radio-condition and handover segments for further investigation, but it lacks independent cell counters, topology, maintenance events, and verified incident labels. These findings are leads, not causal conclusions or incident alerts.

## Provenance

- Metrics were computed by the C library via the Parquet adapter and recorded in `cadence-c-summary.json`.
- Daily outlier results are in `cadence-daily-metrics.csv` and `cadence-analytics-report.md`.
- The narrative was AI-assisted in this session using the aggregate outputs. The raw Parquet dataset was not sent to an external model. A repeatable API-backed AI generation step is not configured yet.
