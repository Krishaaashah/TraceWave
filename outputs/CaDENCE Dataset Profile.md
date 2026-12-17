# CaDENCE Dataset Profile

## Scope

- Source: CaDENCE release v1.4, read from the full Parquet folder.
- Period: 2024-03-09 to 2024-06-14 (98 daily files).
- Rows scanned: 125,532,358.
- Parquet size: 511,698,251 bytes (511.7 MB).
- Missingness: all 20 columns are reported as 0% missing in the supplied metadata.

## Outcome distribution

- Dropped-call labeled rows: 21,901,334 (17.45%).
- Non-drop rows: 103,631,024 (82.55%).
- This release is intentionally enriched for drops; the percentage above is not an estimate of the real-world drop rate.

## Group comparisons within the released data

These percentages are the share labeled `is_drop = true` inside each group **in this release only**. They are descriptive comparisons, not real-world call-drop rates.

### By disconnect RAT code

| RAT code | Drop-labeled | Non-drop | Drop share in release group |
|---:|---:|---:|---:|
| 13 | 16,503,711 | 93,581,576 | 14.99% |
| 18 | 2,891,375 | 5,393,954 | 34.90% |
| 20 | 2,506,248 | 4,655,494 | 34.99% |

### By RSRP band

| RSRP band (dBm) | Drop-labeled | Non-drop | Drop share in release group |
|---|---:|---:|---:|
| below -115 | 2,306,660 | 3,557,828 | 39.33% |
| -115 to -106 | 5,495,578 | 19,815,466 | 21.71% |
| -105 to -96 | 6,521,110 | 31,314,973 | 17.24% |
| -95 to -86 | 4,322,681 | 26,067,280 | 14.22% |
| -85 to -76 | 2,203,200 | 15,365,454 | 12.54% |
| -75 or stronger | 1,052,105 | 7,510,023 | 12.29% |

### By RAT handover flag

| Handover flag | Drop-labeled | Non-drop | Drop share in release group |
|---|---:|---:|---:|
| True | 14,678,338 | 55,744,569 | 20.84% |
| False | 7,222,996 | 47,886,455 | 13.11% |
## Mean signal values by label

| Label | Mean RSRP (dBm) | Mean RSRQ (dB) |
|---|---:|---:|
| non drop | -95.34 | -12.04 |
| drop | -99.77 | -12.78 |

### Dropped calls by disconnect RAT code

| Group | Records | Share within displayed outcome |
|---|---:|---:|
| 13 | 16,503,711 | 75.35% |
| 18 | 2,891,375 | 13.20% |
| 20 | 2,506,248 | 11.44% |

### Dropped calls by RSRP band (descriptive bins)

| Group | Records | Share within displayed outcome |
|---|---:|---:|
| -105..-96 | 6,521,110 | 29.77% |
| -115..-106 | 5,495,578 | 25.09% |
| -95..-86 | 4,322,681 | 19.74% |
| <-115 | 2,306,660 | 10.53% |
| -85..-76 | 2,203,200 | 10.06% |
| >=-75 | 1,052,105 | 4.80% |

### Dropped calls by handover flag

| Group | Records | Share within displayed outcome |
|---|---:|---:|
| True | 14,678,338 | 67.02% |
| False | 7,222,996 | 32.98% |

## Interpretation limits

- `is_drop` is the released event label. These records describe call disconnections and radio context, not a full operator CDR plus network-counter timeline.
- Group differences are associations. They do not prove a particular signal condition or RAT transition caused the drop.
- This profile provides a data inventory and descriptive starting point; the first C library feature should compute reproducible grouped counts and summaries.

## Proposed first C-library calculations

1. Total labeled events and counts by `is_drop`.
2. Drop/non-drop counts by `disconnectRAT`, `rat_handover`, and coarse RSRP/RSRQ bands.
3. Mean/median signal measures by outcome (median can be added after deciding on streaming/quantile requirements).
4. Structured output that preserves denominators and marks the release as drop-enriched.

