"""Validate UCI observations and represent gaps on the dataset-local clock."""

import csv
from datetime import date, datetime, time, timedelta
from hashlib import sha256
from io import StringIO
from pathlib import Path

import pandas as pd

DATASET_URL = "https://archive.ics.uci.edu/dataset/275/bike-sharing-dataset"
ARCHIVE_URL = "https://archive.ics.uci.edu/static/public/275/bike%2Bsharing%2Bdataset.zip"
HOUR_CSV_SHA256 = "e03de4ee4ef4dc376ac6e04bf829673c6269e8eba5c60fa121640fa2f829504f"
START = datetime(2011, 1, 1)
END = datetime(2013, 1, 1)
TRAIN_END = datetime(2012, 10, 1)
ONE_HOUR = timedelta(hours=1)

COLUMNS = (
    "instant", "dteday", "season", "yr", "mnth", "hr", "holiday", "weekday",
    "workingday", "weathersit", "temp", "atemp", "hum", "windspeed",
    "casual", "registered", "cnt",
)
NORMALIZED = ("temp", "atemp", "hum", "windspeed")
INTEGER_RANGES = {
    "instant": (1, None),
    "season": (1, 4),
    "yr": (0, 1),
    "mnth": (1, 12),
    "hr": (0, 23),
    "holiday": (0, 1),
    "weekday": (0, 6),
    "workingday": (0, 1),
    "weathersit": (1, 4),
    "casual": (0, None),
    "registered": (0, None),
    "cnt": (0, None),
}
COLUMN_TYPES = {
    column: "datetime64[ns]" if column == "dteday" else
    "float64" if column in NORMALIZED else "Int64"
    for column in COLUMNS
}


def verify_hour_csv(payload: bytes) -> str:
    """Check the unmodified upstream CSV bytes before parsing."""
    digest = sha256(payload).hexdigest()
    if digest != HOUR_CSV_SHA256:
        raise ValueError(f"hour.csv SHA-256 mismatch: expected {HOUR_CSV_SHA256}, got {digest}")
    return digest


def _parse_date(raw: str) -> date:
    day = date.fromisoformat(raw)
    if raw != day.isoformat():
        raise ValueError("dteday must be in YYYY-MM-DD format")
    return day


def _parse_integer(column: str, raw: str) -> int:
    if not raw.isascii() or not raw.isdecimal():
        raise ValueError(f"{column} must be a nonnegative integer")
    value = int(raw)
    minimum, maximum = INTEGER_RANGES[column]
    if not minimum <= value <= (maximum if maximum is not None else 2**63 - 1):
        raise ValueError(f"{column} out of range")
    return value


def _parse_row(row: list[str], day: date) -> tuple[datetime, dict]:
    record = {}
    for column, raw in zip(COLUMNS, row, strict=True):
        if column == "dteday":
            record[column] = day
        elif column in NORMALIZED:
            value = float(raw)
            if not 0 <= value <= 1:
                raise ValueError(f"{column} must be normalized in [0, 1]")
            record[column] = value
        else:
            record[column] = _parse_integer(column, raw)

    timestamp = datetime.combine(day, time(hour=record["hr"]))
    if not START <= timestamp < END:
        raise ValueError("timestamp outside the 2011-2012 dataset period")
    source_weekday = (day.weekday() + 1) % 7
    workingday = int(day.weekday() < 5 and not record["holiday"])
    if (record["yr"], record["mnth"], record["weekday"], record["workingday"]) != (
        day.year - START.year, day.month, source_weekday, workingday
    ):
        raise ValueError("calendar fields disagree with the source date or holiday flag")
    if record["casual"] + record["registered"] != record["cnt"]:
        raise ValueError("casual + registered must equal cnt")
    return timestamp, record


def parse_hour_csv(payload: bytes, *, before: date | None = None) -> pd.DataFrame:
    """Parse observed rows in source order, optionally stopping before a date."""
    rows = csv.reader(StringIO(payload.decode("utf-8"), newline=""), strict=True)
    if next(rows, None) != list(COLUMNS):
        raise ValueError("unexpected hour.csv header")

    records = []
    timestamps = []
    seen = set()
    previous_id = 0
    for row in rows:
        try:
            if len(row) != len(COLUMNS):
                raise ValueError(f"expected {len(COLUMNS)} columns, got {len(row)}")
            day = _parse_date(row[1])
            if before is not None and day >= before:
                break
            stamp, record = _parse_row(row, day)
            if stamp in seen:
                raise ValueError(f"duplicate timestamp {stamp.isoformat()}")
            if timestamps and stamp < timestamps[-1]:
                raise ValueError("timestamps must be in chronological order")
            if record["instant"] <= previous_id:
                raise ValueError("instant must increase in source order")
        except ValueError as error:
            raise ValueError(f"hour.csv line {rows.line_num}: {error}") from error

        seen.add(stamp)
        previous_id = record["instant"]
        timestamps.append(stamp)
        records.append(record)

    if not records:
        raise ValueError("hour.csv contains no observations in the requested period")
    index = pd.DatetimeIndex(timestamps, name="timestamp")
    return pd.DataFrame.from_records(records, columns=COLUMNS, index=index).astype(COLUMN_TYPES)


def hourly_index(start: datetime = START, end: datetime = END) -> pd.DatetimeIndex:
    """Return the fixed dataset-local hourly index with an exclusive upper bound."""
    return pd.date_range(start, end, freq="h", inclusive="left", name="timestamp")


def missing_hour_runs(observed: pd.DatetimeIndex, hours: pd.DatetimeIndex) -> list[dict]:
    """List inclusive contiguous missing-hour bounds before any reindex or fill."""
    runs = []
    start = previous = None
    for stamp in hours.difference(observed):
        if previous is not None and stamp - previous != ONE_HOUR:
            runs.append(_gap(start, previous))
            start = None
        if start is None:
            start = stamp
        previous = stamp
    if start is not None:
        runs.append(_gap(start, previous))
    return runs


def _gap(start: pd.Timestamp, end: pd.Timestamp) -> dict:
    return {
        "start": start.isoformat(),
        "end": end.isoformat(),
        "hours": (end - start) // ONE_HOUR + 1,
    }


def reindex_hourly(observed: pd.DataFrame, hours: pd.DatetimeIndex) -> pd.DataFrame:
    """Leave missing values in place and retain the source-row presence mask."""
    grid = observed.reindex(hours)
    grid["source_row"] = hours.isin(observed.index)
    return grid


def load_train_hourly(path: Path) -> pd.DataFrame:
    """Verify the source bytes, then parse and return observations only from Train."""
    payload = path.read_bytes()
    verify_hour_csv(payload)
    train = parse_hour_csv(payload, before=TRAIN_END.date())
    return reindex_hourly(train, hourly_index(end=TRAIN_END))
