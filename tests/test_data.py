from datetime import date, datetime, timedelta
from hashlib import sha256

import pandas as pd
import pytest

from ml import data
from scripts.prepare_data import audit_hour_csv


def sample(*rows: str) -> bytes:
    return ("\n".join([",".join(data.COLUMNS), *rows]) + "\n").encode("utf-8")


def row(instant, day, hour, cnt=5, **overrides):
    stamp = date.fromisoformat(day)
    values = {
        "instant": instant, "dteday": day, "season": 1, "yr": stamp.year - 2011,
        "mnth": stamp.month, "hr": hour, "holiday": 0,
        "weekday": (stamp.weekday() + 1) % 7, "workingday": int(stamp.weekday() < 5),
        "weathersit": 1, "temp": "0.2", "atemp": "0.3", "hum": "0.5",
        "windspeed": "0.1", "casual": 0, "registered": cnt, "cnt": cnt,
    }
    values.update(overrides)
    return ",".join(str(values[col]) for col in data.COLUMNS)


def test_schema_and_local_hour():
    observed = data.parse_hour_csv(sample(row(1, "2011-01-01", 8)))
    assert list(observed.columns) == list(data.COLUMNS)
    assert observed.index.name == "timestamp"
    assert observed.index.tz is None
    assert observed.index.tolist() == [pd.Timestamp("2011-01-01 08:00")]
    assert str(observed["cnt"].dtype) == "Int64"
    assert observed.iloc[0]["cnt"] == 5


@pytest.mark.parametrize(("payload", "message"), [
    (b"wrong,header\n", "unexpected hour.csv header"),
    (sample(), "no observations"),
    (sample(row(1, "2011-01-01", 0) + ",extra"), "expected 17 columns"),
    (sample(row(1, "2011-01-01", 0, temp="nan")), "normalized"),
    (sample(row(1, "2011-01-01", 0, hum="1.1")), "normalized"),
    (sample(row(1, "2011-01-01", 0, cnt="2.5")), "nonnegative integer"),
    (sample(row(1, "2011-01-01", 24)), "hr out of range"),
    (sample(row(1, "2011-01-01", 0, weathersit=0)), "weathersit out of range"),
    (sample(row(1, "2011-01-01", 0, casual=1)), "casual [+] registered"),
    (sample(row(1, "2011-01-01", 0, workingday=1)), "calendar fields"),
    (sample(row(1, "2011-01-01", 0, weekday=3)), "calendar fields"),
    (sample(row(1, "2013-01-01", 0, yr=1)), "outside the 2011-2012"),
    (sample(row(1, "2010-12-31", 23, yr=0)), "outside the 2011-2012"),
    (sample(row(1, "2011-01-01", 0), row(2, "2011-01-01", 0)), "duplicate timestamp"),
    (sample(row(1, "2011-01-01", 2), row(2, "2011-01-01", 1)), "chronological order"),
    (sample(row(2, "2011-01-01", 1), row(2, "2011-01-01", 2)), "instant must increase"),
])
def test_rejects_invalid_observations(payload, message):
    with pytest.raises(ValueError, match=message):
        data.parse_hour_csv(payload)


def test_verified_bytes_reject_altered_file(monkeypatch):
    payload = sample(row(1, "2011-01-01", 0))
    expected = sha256(payload).hexdigest()
    monkeypatch.setattr(data, "HOUR_CSV_SHA256", expected)
    assert data.verify_hour_csv(payload) == expected
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        data.verify_hour_csv(payload + b"\n")


def test_grid_preserves_gaps_and_observed_zero():
    observed = data.parse_hour_csv(sample(row(1, "2011-01-01", 1, 0), row(2, "2011-01-01", 4)))
    hours = data.hourly_index(data.START, data.START + timedelta(hours=6))
    assert data.missing_hour_runs(observed.index, hours) == [
        {"start": "2011-01-01T00:00:00", "end": "2011-01-01T00:00:00", "hours": 1},
        {"start": "2011-01-01T02:00:00", "end": "2011-01-01T03:00:00", "hours": 2},
        {"start": "2011-01-01T05:00:00", "end": "2011-01-01T05:00:00", "hours": 1},
    ]
    grid = data.reindex_hourly(observed, hours)
    assert grid.index.equals(hours)
    assert grid["source_row"].tolist() == [False, True, False, False, True, False]
    assert grid["cnt"].isna().tolist() == [True, False, True, True, False, True]
    assert grid.loc["2011-01-01 01:00", "cnt"] == 0
    assert pd.isna(grid.loc["2011-01-01 02:00", "temp"])


def test_audit_counts_reconcile_with_full_clock(monkeypatch):
    payload = sample(row(1, "2011-01-01", 0), row(2, "2012-12-31", 23))
    monkeypatch.setattr(data, "HOUR_CSV_SHA256", sha256(payload).hexdigest())
    report = audit_hour_csv(payload)
    assert report["source"]["sha256"] == sha256(payload).hexdigest()
    assert report["first_observed"] == "2011-01-01T00:00:00"
    assert report["last_observed"] == "2012-12-31T23:00:00"
    assert report["grid_hours"] == 24 * 731
    assert report["missing_hours"] + report["observed_rows"] == report["grid_hours"]
    assert report["gap_count"] == 1
    assert report["gaps"][0]["hours"] == report["missing_hours"]
    assert report["schema"]["temp"] == "float64"


def test_train_stops_before_reading_held_out_counts(monkeypatch, tmp_path):
    payload = sample(
        row(1, "2012-09-30", 23, cnt=8),
        row(2, "2012-10-01", 0, cnt="unparseable validation target"),
        row(3, "2012-12-01", 0, cnt="unparseable test target"),
    )
    monkeypatch.setattr(data, "HOUR_CSV_SHA256", sha256(payload).hexdigest())
    source = tmp_path / "hour.csv"
    source.write_bytes(payload)
    grid = data.load_train_hourly(source)
    assert grid.index[0] == datetime(2011, 1, 1)
    assert grid.index[-1] == datetime(2012, 9, 30, 23)
    assert grid["source_row"].sum() == 1
    assert grid["cnt"].dropna().tolist() == [8]
