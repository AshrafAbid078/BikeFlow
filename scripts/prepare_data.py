"""Fetch or import the canonical hour.csv and write a reproducible data audit."""

import argparse
import csv
import json
import sys
from io import BytesIO
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import urlopen
from zipfile import BadZipFile, ZipFile

from ml.data import (
    ARCHIVE_URL,
    DATASET_URL,
    NORMALIZED,
    hourly_index,
    missing_hour_runs,
    parse_hour_csv,
    reindex_hourly,
    verify_hour_csv,
)

DEFAULT_DATA = Path("data/raw/hour.csv")
DEFAULT_REPORT = Path("artifacts/reports/data_audit.json")
MAX_ARCHIVE_BYTES = 2_000_000
MAX_CSV_BYTES = 2_000_000


def download_hour_csv() -> bytes:
    with urlopen(ARCHIVE_URL, timeout=30) as response:
        payload = response.read(MAX_ARCHIVE_BYTES + 1)
    if len(payload) > MAX_ARCHIVE_BYTES:
        raise ValueError("UCI archive exceeds the download size limit")
    with ZipFile(BytesIO(payload)) as archive:
        item = archive.getinfo("hour.csv")
        if item.file_size > MAX_CSV_BYTES:
            raise ValueError("UCI hour.csv exceeds the size limit")
        return archive.read(item)


def audit_hour_csv(payload: bytes) -> dict:
    digest = verify_hour_csv(payload)
    observed = parse_hour_csv(payload)
    hours = hourly_index()
    gaps = missing_hour_runs(observed.index, hours)
    grid = reindex_hourly(observed, hours)
    missing = int((~grid["source_row"]).sum())
    if missing != sum(gap["hours"] for gap in gaps) or missing != int(grid["cnt"].isna().sum()):
        raise RuntimeError("Gap audit disagrees with the hourly grid")

    return {
        "source": {
            "dataset": "UCI Bike Sharing",
            "author": "Hadi Fanaee-T",
            "year": 2013,
            "doi": "10.24432/C5W894",
            "license": "CC BY 4.0",
            "url": DATASET_URL,
            "archive_url": ARCHIVE_URL,
            "file": "hour.csv",
            "sha256": digest,
            "bytes": len(payload),
        },
        "clock": "dataset-local hourly timestamps without timezone conversion",
        "schema": {column: str(dtype) for column, dtype in observed.dtypes.items()},
        "normalized_columns": list(NORMALIZED),
        "observed_rows": len(observed),
        "first_observed": observed.index[0].isoformat(),
        "last_observed": observed.index[-1].isoformat(),
        "first_grid_hour": hours[0].isoformat(),
        "last_grid_hour": hours[-1].isoformat(),
        "grid_hours": len(grid),
        "missing_hours": missing,
        "gap_count": len(gaps),
        "gaps": gaps,
    }


def write_atomic(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pending = None
    try:
        with NamedTemporaryFile(dir=path.parent, prefix=f".{path.name}.", delete=False) as handle:
            pending = Path(handle.name)
            handle.write(payload)
        pending.replace(path)
    finally:
        if pending is not None:
            pending.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local-file", type=Path, help="Use the original local hour.csv without a download")
    parser.add_argument("--output", type=Path, default=DEFAULT_DATA, help="Destination for verified hour.csv")
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT, help="Destination for the audit JSON")
    args = parser.parse_args()

    if args.report.resolve() == args.output.resolve() or (
        args.local_file and args.report.resolve() == args.local_file.resolve()
    ):
        parser.error("the report must be separate from the input and output CSV")

    try:
        payload = args.local_file.read_bytes() if args.local_file else download_hour_csv()
        report = audit_hour_csv(payload)
        write_atomic(args.output, payload)
        write_atomic(args.report, (json.dumps(report, indent=2) + "\n").encode("utf-8"))
    except (OSError, ValueError, csv.Error, BadZipFile, KeyError) as error:
        print(f"Data preparation failed: {error}", file=sys.stderr)
        return 1

    print(f"Verified {report['observed_rows']:,} observations across {report['grid_hours']:,} hours")
    print(f"Missing: {report['missing_hours']:,} hours in {report['gap_count']:,} gaps")
    print(f"Source file: {args.output}")
    print(f"Audit report: {args.report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
