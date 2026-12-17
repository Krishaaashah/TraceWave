"""Stream CaDENCE Parquet events through the C call-analysis library."""

from __future__ import annotations

import argparse
import ctypes
import json
from pathlib import Path

import numpy as np
import pyarrow.dataset as ds


class CEvent(ctypes.Structure):
    _fields_ = [
        ("disconnect_rat", ctypes.c_int16),
        ("is_drop", ctypes.c_uint8),
        ("rat_handover", ctypes.c_uint8),
        ("has_signal", ctypes.c_uint8),
        ("rsrp_dbm", ctypes.c_int16),
        ("rsrq_db", ctypes.c_int16),
    ]


EVENT_DTYPE = np.dtype(
    [
        ("disconnect_rat", np.int16),
        ("is_drop", np.uint8),
        ("rat_handover", np.uint8),
        ("has_signal", np.uint8),
        ("rsrp_dbm", np.int16),
        ("rsrq_db", np.int16),
    ],
    align=True,
)


class OutcomeCounts(ctypes.Structure):
    _fields_ = [
        ("drop_labeled", ctypes.c_uint64),
        ("non_drop", ctypes.c_uint64),
    ]


class RatGroup(ctypes.Structure):
    _fields_ = [
        ("disconnect_rat", ctypes.c_int16),
        ("outcomes", OutcomeCounts),
    ]


class Summary(ctypes.Structure):
    _fields_ = [
        ("total_events", ctypes.c_uint64),
        ("drop_labeled_events", ctypes.c_uint64),
        ("non_drop_events", ctypes.c_uint64),
        ("by_handover", OutcomeCounts * 2),
        ("by_rsrp_band", OutcomeCounts * 6),
        ("by_rsrq_band", OutcomeCounts * 5),
        ("disconnect_rat_group_count", ctypes.c_size_t),
        ("disconnect_rat_groups", RatGroup * 16),
        ("rsrp_sum_drop_dbm", ctypes.c_int64),
        ("rsrp_count_drop", ctypes.c_uint64),
        ("rsrq_sum_drop_db", ctypes.c_int64),
        ("rsrq_count_drop", ctypes.c_uint64),
        ("rsrp_sum_non_drop_dbm", ctypes.c_int64),
        ("rsrp_count_non_drop", ctypes.c_uint64),
        ("rsrq_sum_non_drop_db", ctypes.c_int64),
        ("rsrq_count_non_drop", ctypes.c_uint64),
    ]


RSRP_LABELS = [
    "below -115 dBm",
    "-115 to -106 dBm",
    "-105 to -96 dBm",
    "-95 to -86 dBm",
    "-85 to -76 dBm",
    "-75 dBm or stronger",
]
RSRQ_LABELS = [
    "below -16 dB",
    "-16 to -14 dB",
    "-13 to -11 dB",
    "-10 to -8 dB",
    "-7 dB or stronger",
]


def parse_args() -> argparse.Namespace:
    project_root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dataset",
        type=Path,
        default=Path(r"C:\Users\krisha\Desktop\incedo-project\dataset\data_by_date"),
        help="CaDENCE data_by_date directory (Parquet partitions).",
    )
    parser.add_argument(
        "--library",
        type=Path,
        default=project_root / "build" / "call_analysis.dll",
        help="Path to the compiled call-analysis shared library.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=project_root.parent / "outputs" / "cadence-c-summary.json",
        help="Where to write the JSON summary.",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=262_144,
        help="Parquet rows passed to the C API per batch.",
    )
    return parser.parse_args()


def load_library(path: Path):
    if not path.is_file():
        raise FileNotFoundError(f"C library not found: {path}")
    library = ctypes.CDLL(str(path))
    library.ta_analyzer_create.argtypes = []
    library.ta_analyzer_create.restype = ctypes.c_void_p
    library.ta_analyzer_destroy.argtypes = [ctypes.c_void_p]
    library.ta_analyzer_destroy.restype = None
    library.ta_analyzer_add_events.argtypes = [
        ctypes.c_void_p,
        ctypes.POINTER(CEvent),
        ctypes.c_size_t,
        ctypes.POINTER(ctypes.c_size_t),
    ]
    library.ta_analyzer_add_events.restype = ctypes.c_int
    library.ta_analyzer_get_summary.argtypes = [
        ctypes.c_void_p,
        ctypes.POINTER(Summary),
    ]
    library.ta_analyzer_get_summary.restype = ctypes.c_int
    library.ta_status_message.argtypes = [ctypes.c_int]
    library.ta_status_message.restype = ctypes.c_char_p
    return library


def numpy_column(batch, name: str) -> np.ndarray:
    return batch.column(batch.schema.get_field_index(name)).to_numpy(zero_copy_only=False)


def batch_to_events(batch) -> np.ndarray:
    for required in ("disconnectRAT", "is_drop", "rat_handover"):
        if batch.column(batch.schema.get_field_index(required)).null_count:
            raise ValueError(f"Required column {required} contains null values")

    events = np.zeros(len(batch), dtype=EVENT_DTYPE)
    events["disconnect_rat"] = numpy_column(batch, "disconnectRAT").astype(np.int16, copy=False)
    events["is_drop"] = numpy_column(batch, "is_drop").astype(np.uint8, copy=False)
    events["rat_handover"] = numpy_column(batch, "rat_handover").astype(np.uint8, copy=False)

    rsrp = batch.column(batch.schema.get_field_index("rsrp"))
    rsrq = batch.column(batch.schema.get_field_index("rsrq"))
    rsrp_valid = rsrp.is_valid().to_numpy(zero_copy_only=False)
    rsrq_valid = rsrq.is_valid().to_numpy(zero_copy_only=False)
    has_signal = np.logical_and(rsrp_valid, rsrq_valid)
    events["has_signal"] = has_signal.astype(np.uint8, copy=False)
    if has_signal.any():
        events["rsrp_dbm"] = rsrp.fill_null(0).to_numpy(zero_copy_only=False).astype(np.int16, copy=False)
        events["rsrq_db"] = rsrq.fill_null(0).to_numpy(zero_copy_only=False).astype(np.int16, copy=False)
    return events


def counts_json(counts: OutcomeCounts) -> dict[str, int]:
    return {
        "drop_labeled": int(counts.drop_labeled),
        "non_drop": int(counts.non_drop),
    }


def mean_or_none(total: int, count: int) -> float | None:
    return round(total / count, 4) if count else None


def summary_json(summary: Summary) -> dict:
    rat_groups = []
    for index in range(summary.disconnect_rat_group_count):
        group = summary.disconnect_rat_groups[index]
        rat_groups.append(
            {
                "disconnect_rat": int(group.disconnect_rat),
                **counts_json(group.outcomes),
            }
        )

    signal = {
        "drop_labeled": {
            "rsrp_mean_dbm": mean_or_none(summary.rsrp_sum_drop_dbm, summary.rsrp_count_drop),
            "rsrp_count": int(summary.rsrp_count_drop),
            "rsrq_mean_db": mean_or_none(summary.rsrq_sum_drop_db, summary.rsrq_count_drop),
            "rsrq_count": int(summary.rsrq_count_drop),
        },
        "non_drop": {
            "rsrp_mean_dbm": mean_or_none(summary.rsrp_sum_non_drop_dbm, summary.rsrp_count_non_drop),
            "rsrp_count": int(summary.rsrp_count_non_drop),
            "rsrq_mean_db": mean_or_none(summary.rsrq_sum_non_drop_db, summary.rsrq_count_non_drop),
            "rsrq_count": int(summary.rsrq_count_non_drop),
        },
    }

    return {
        "total_events": int(summary.total_events),
        "drop_labeled_events": int(summary.drop_labeled_events),
        "non_drop_events": int(summary.non_drop_events),
        "drop_labeled_share_within_release": (
            round(summary.drop_labeled_events / summary.total_events, 6)
            if summary.total_events
            else None
        ),
        "by_disconnect_rat": rat_groups,
        "by_handover": {
            "false": counts_json(summary.by_handover[0]),
            "true": counts_json(summary.by_handover[1]),
        },
        "by_rsrp_band": [
            {"band": label, **counts_json(summary.by_rsrp_band[index])}
            for index, label in enumerate(RSRP_LABELS)
        ],
        "by_rsrq_band": [
            {"band": label, **counts_json(summary.by_rsrq_band[index])}
            for index, label in enumerate(RSRQ_LABELS)
        ],
        "signal_means": signal,
    }


def main() -> int:
    args = parse_args()
    if args.batch_size <= 0:
        raise ValueError("--batch-size must be positive")
    if not args.dataset.is_dir():
        raise FileNotFoundError(f"Parquet directory not found: {args.dataset}")
    files = sorted(args.dataset.glob("date=*/*.parquet"))
    if not files:
        raise FileNotFoundError(f"No date-partitioned Parquet files found under {args.dataset}")

    if EVENT_DTYPE.itemsize != ctypes.sizeof(CEvent):
        raise RuntimeError("NumPy event layout does not match the C ABI size")
    for name, _ in CEvent._fields_:
        if EVENT_DTYPE.fields[name][1] != getattr(CEvent, name).offset:
            raise RuntimeError(f"NumPy event layout does not match C field {name}")

    library = load_library(args.library)
    analyzer = library.ta_analyzer_create()
    if not analyzer:
        raise MemoryError("C library could not allocate an analyzer")

    rows_read = 0
    try:
        parquet_dataset = ds.dataset([str(path) for path in files], format="parquet")
        scanner = parquet_dataset.scanner(
            columns=["is_drop", "disconnectRAT", "rat_handover", "rsrp", "rsrq"],
            batch_size=args.batch_size,
            use_threads=True,
        )
        for batch in scanner.to_batches():
            events = batch_to_events(batch)
            processed = ctypes.c_size_t()
            event_pointer = events.ctypes.data_as(ctypes.POINTER(CEvent))
            status = library.ta_analyzer_add_events(
                analyzer,
                event_pointer,
                len(events),
                ctypes.byref(processed),
            )
            if status != 0:
                message = library.ta_status_message(status).decode("utf-8", errors="replace")
                raise RuntimeError(
                    f"C library rejected a batch after {processed.value} records: {message}"
                )
            rows_read += processed.value
        summary = Summary()
        status = library.ta_analyzer_get_summary(analyzer, ctypes.byref(summary))
        if status != 0:
            message = library.ta_status_message(status).decode("utf-8", errors="replace")
            raise RuntimeError(f"C library could not return summary: {message}")
        if summary.total_events != rows_read:
            raise RuntimeError(
                f"C summary has {summary.total_events} events but the adapter accepted {rows_read}"
            )
        result = {
            "dataset": {
                "name": "CaDENCE release v1.4",
                "date_start": "2024-03-09",
                "date_end": "2024-06-14",
                "parquet_files": len(files),
                "rows_read": rows_read,
                "sampling_note": "Drop-enriched release; shares are descriptive within this release, not population drop rates.",
            },
            "analysis": summary_json(summary),
        }
    finally:
        library.ta_analyzer_destroy(analyzer)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Read {rows_read:,} rows from {len(files)} Parquet files.")
    print(f"Wrote C-library summary to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
