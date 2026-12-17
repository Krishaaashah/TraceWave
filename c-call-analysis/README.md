# Call Analysis C Library

A small C11 library for deterministic summaries of normalized call-disconnection events. This is the first project slice: it does not parse Parquet/CSV, call an AI model, or infer a root cause.

## What it calculates

- Total, drop-labeled, and non-drop event counts
- Counts by disconnect RAT code and RAT-handover flag
- Counts by fixed integer RSRP and RSRQ bands
- Signal sums and counts by outcome, so a caller can calculate the means

All counts describe the records passed to this library. A proportion derived from them is a **share within those records**, not automatically a population or network failure rate. This matters for CaDENCE because the released data are enriched for dropped calls.

## API flow

1. Create a `ta_analyzer` with `ta_analyzer_create()`.
2. Convert input rows to normalized `ta_event` records and pass a batch to `ta_analyzer_add_events()` (or one row to `ta_analyzer_add_event()`).
3. Copy accumulated results with `ta_analyzer_get_summary()`.
4. Destroy the analyzer with `ta_analyzer_destroy()`.

The analyzer owns its memory. The caller owns every event and summary object. Invalid events are rejected without changing the accumulated summary. An analyzer is not internally synchronized; use one analyzer per worker or protect shared access externally.

`ta_event` currently accepts a non-negative disconnect RAT code, an outcome label, a handover flag, and optional integer signal measurements. When signal data are present, accepted ranges are RSRP `[-200, 0]` dBm and RSRQ `[-100, 0]` dB. Missing signal data still contribute to event totals and categorical counts, but not signal bands or means. `ta_analyzer_add_events()` reports how many rows were accepted if it encounters an invalid row partway through a batch.

## Build

Requires CMake 3.16 or newer and a C11 compiler.

```powershell
cmake -S . -B build
cmake --build build --config Release
```

The library is built as a shared library so the Python adapter can call it. The example executable is built alongside it. Run the included small illustrative example with:

```powershell
.\build\call_analysis_example.exe
```

The example records are illustrative and are not included in the CaDENCE analysis.

## Stream the CaDENCE Parquet files through C

The Python adapter uses `pyarrow` to read date partitions in batches, builds a compact C-compatible event array, and passes each batch through the C library. It avoids loading the full dataset into memory.

```powershell
python -m pip install -r .\python\requirements.txt
python .\python\cadence_to_c_summary.py `
  --dataset "C:\Users\krisha\Desktop\incedo-project\dataset\data_by_date" `
  --library .\build\call_analysis.dll `
  --output "..\outputs\cadence-c-summary.json"
```

The output includes counts by outcome, disconnect RAT, handover, and signal bands, plus signal means. All proportions are labeled as shares within the provided release; the program does not describe them as population drop rates or causal findings.

## CaDENCE mapping

The current CaDENCE columns map as follows:

| CaDENCE column | C field |
|---|---|
| `disconnectRAT` | `disconnect_rat` |
| `is_drop` | `is_drop` |
| `rat_handover` | `rat_handover` |
| `rsrp` | `rsrp_dbm` |
| `rsrq` | `rsrq_db` |
| Both `rsrp` and `rsrq` present | `has_signal = 1` |

The library's bands are integer ranges: RSRP `< -115`, `[-115,-105)`, `[-105,-95)`, `[-95,-85)`, `[-85,-75)`, and `>= -75`; RSRQ `< -16`, `[-16,-13)`, `[-13,-10)`, `[-10,-7)`, and `>= -7`.

The C core is intentionally independent of a specific data file format. A later Python or C adapter can read Parquet and feed normalized events into this API.
