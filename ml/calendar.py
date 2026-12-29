"""Known dataset-local calendar facts for the 2011-2012 replay."""

import numpy as np
import pandas as pd

from ml.data import END, START

# Dates from the UCI source calendar fields. The lookup is independent of hourly
# row availability, weather and demand. Season changes use the source day boundaries.
HOLIDAYS = pd.DatetimeIndex([
    "2011-01-17", "2011-02-21", "2011-04-15", "2011-05-30", "2011-07-04",
    "2011-09-05", "2011-10-10", "2011-11-11", "2011-11-24", "2011-12-26",
    "2012-01-02", "2012-01-16", "2012-02-20", "2012-04-16", "2012-05-28",
    "2012-07-04", "2012-09-03", "2012-10-08", "2012-11-12", "2012-11-22",
    "2012-12-25",
])
CALENDAR_COLUMNS = (
    "hour", "weekday", "month", "season", "holiday", "working_day", "weekend",
    "hour_sin", "hour_cos", "weekday_sin", "weekday_cos",
)


def calendar_features(hours: pd.DatetimeIndex) -> pd.DataFrame:
    if hours.tz is not None or ((hours < START) | (hours >= END)).any():
        raise ValueError("Calendar requires dataset-local timestamps in 2011-2012")
    hour = hours.hour.to_numpy()
    weekday = hours.dayofweek.to_numpy()
    month_day = hours.month.to_numpy() * 100 + hours.day.to_numpy()
    season = np.select(
        [
            (321 <= month_day) & (month_day < 621),
            (621 <= month_day) & (month_day < 923),
            (923 <= month_day) & (month_day < 1221),
        ],
        [2, 3, 4],
        default=1,
    )
    holiday = hours.normalize().isin(HOLIDAYS)
    weekend = weekday >= 5
    return pd.DataFrame(
        {
            "hour": hour,
            "weekday": weekday,
            "month": hours.month,
            "season": season,
            "holiday": holiday,
            "working_day": ~(holiday | weekend),
            "weekend": weekend,
            "hour_sin": np.sin(2 * np.pi * hour / 24),
            "hour_cos": np.cos(2 * np.pi * hour / 24),
            "weekday_sin": np.sin(2 * np.pi * weekday / 7),
            "weekday_cos": np.cos(2 * np.pi * weekday / 7),
        },
        index=hours,
        columns=CALENDAR_COLUMNS,
        dtype="float64",
    )


def validate_source_calendar(observed: pd.DataFrame) -> None:
    """Check known calendar fields against the corresponding upstream row labels."""
    calendar = calendar_features(observed.index)
    expected = {
        "hr": calendar["hour"],
        "weekday": (calendar["weekday"] + 1) % 7,
        "mnth": calendar["month"],
        "season": calendar["season"],
        "holiday": calendar["holiday"],
        "workingday": calendar["working_day"],
    }
    for field, known in expected.items():
        mismatch = observed[field].astype("float64") != known
        if mismatch.any():
            stamp = observed.index[mismatch][0]
            raise ValueError(f"Known calendar disagrees with source {field} at {stamp.isoformat()}")
