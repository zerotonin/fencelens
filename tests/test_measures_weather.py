# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_measures_weather                               ║
# ║  « best source per variable »                                    ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Hourly combination, THI and local days.                         ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Hourly combination per variable, THI, rain on whole local days, space weather."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from fencelens.constants import WEATHER_UNITS
from fencelens.measures.calendar import (
    compute_day_hours,
    count_hour_starts,
    find_local_days,
    format_days,
)
from fencelens.measures.weather import (
    combine_hourly,
    find_missing_variables,
    summarise_hours,
    summarise_space_weather,
    to_hourly,
)
from fencelens.weather.thi import compute_thi_nrc

ZONE = "Europe/Berlin"


def series(start: str, n: int, step_min: int, **values) -> pd.DataFrame:
    """A weather table; times label the end of each step."""
    times = pd.Timestamp(start) + pd.to_timedelta(np.arange(1, n + 1) * step_min, unit="min")
    table = pd.DataFrame({"time": times, **dict.fromkeys(WEATHER_UNITS, np.nan)})
    for name, value in values.items():
        table[name] = value
    return table


def test_hourly_means_and_sums_of_complete_hours():
    rain = [1.0] * 11 + [np.nan]
    hourly = to_hourly(
        series("2026-06-01T00:00Z", 12, 10, air_temp=np.arange(12.0), precipitation=rain)
    )
    assert hourly["air_temp"].tolist() == [2.5, 8.5]
    assert hourly["precipitation"].iloc[0] == 6.0 and np.isnan(hourly["precipitation"].iloc[1])


def test_each_variable_comes_from_the_first_source_that_has_it():
    primary = series("2026-06-01T00:00Z", 6, 10, air_temp=20.0, rel_humidity=50.0)
    second = series("2026-06-01T00:00Z", 1, 60, air_temp=99.0, shortwave_radiation=300.0)
    combined = combine_hourly((primary, second))
    assert combined["air_temp"].iloc[0] == 20.0
    assert combined["shortwave_radiation"].iloc[0] == 300.0
    assert combine_hourly(()).empty


def test_rain_counts_only_on_complete_local_days():
    # 2026-10-25 has 25 hours in Berlin (summer time ends).
    hourly = combine_hourly(
        (series("2026-10-24T20:00Z", 30, 60, air_temp=10.0, rel_humidity=80.0, precipitation=1.0),)
    )
    days = summarise_hours(hourly, ZONE)
    day = pd.Timestamp("2026-10-25")
    assert days.loc[day, "precipitation"] == 25.0
    assert np.isnan(days.loc[pd.Timestamp("2026-10-24"), "precipitation"])
    expected = compute_thi_nrc(pd.Series([10.0]), pd.Series([80.0])).iloc[0]
    assert days.loc[day, "thi_max"] == pytest.approx(expected)
    assert np.isnan(days.loc[day, "thi_adjusted_max"])


def test_space_weather_belongs_to_the_day_of_its_start():
    space = pd.DataFrame(
        {"time": pd.to_datetime(["2026-06-01T21:30Z", "2026-06-01T22:00Z"]), "hp30": [7.0, 1.0]}
    )
    days = summarise_space_weather(space, ZONE)
    assert days["hp30_max"].tolist() == [7.0, 1.0]
    assert days["is_gnss_storm"].tolist() == [1.0, 0.0]


def test_variables_no_source_has_are_listed():
    primary = series("2026-06-01T00:00Z", 12, 10, air_temp=20.0, rel_humidity=50.0)
    space = pd.DataFrame({"time": pd.to_datetime([]).tz_localize("UTC"), "hp30": []})
    period = (pd.Timestamp("2026-06-01T00:00Z"), pd.Timestamp("2026-06-01T02:00Z"))
    finding = find_missing_variables((primary,), space, period)
    missing = [example["variable"] for example in finding.examples]
    assert missing == ["wind_speed", "shortwave_radiation", "precipitation", "hp30"]


def test_day_lengths_at_the_clock_changes():
    days = pd.Series(pd.to_datetime(["2026-03-29", "2026-06-01", "2026-10-25"]))
    assert compute_day_hours(days, ZONE).tolist() == [23.0, 24.0, 25.0]


def test_days_where_the_clock_change_skips_midnight():
    # Chile moves clocks from 24:00 to 01:00 in early September.
    days = pd.Series(pd.to_datetime(["2026-09-05", "2026-09-06"]))
    assert compute_day_hours(days, "America/Santiago").tolist() == [24.0, 23.0]
    times = pd.Series(pd.to_datetime(["2026-09-06T04:30Z", "2026-09-06T03:30Z"]))
    assert format_days(find_local_days(times, "America/Santiago")).tolist() == [
        "2026-09-06",
        "2026-09-05",
    ]


def test_half_hour_clock_changes_count_whole_hours():
    days = pd.Series(pd.to_datetime(["2026-04-05", "2026-10-04"]))
    assert compute_day_hours(days, "Australia/Lord_Howe").tolist() == [24.5, 23.5]
    assert count_hour_starts(days, "Australia/Lord_Howe").tolist() == [25, 23]


def test_a_day_with_the_afternoon_missing_gets_no_maximum():
    temps = np.where(np.arange(24) < 12, 15.0, 25.0)
    hourly = combine_hourly(
        (series("2026-06-01T22:00Z", 24, 60, air_temp=temps, rel_humidity=60.0),)
    )
    complete = summarise_hours(hourly, ZONE).loc[pd.Timestamp("2026-06-02")]
    assert complete["air_temp_max"] == 25.0
    gappy = hourly.drop(hourly.index[13:20])
    partial = summarise_hours(gappy, ZONE).loc[pd.Timestamp("2026-06-02")]
    assert np.isnan(partial["air_temp_max"]) and np.isnan(partial["thi_max"])


def test_repeated_weather_times_do_not_break_the_hours():
    source = series("2026-06-01T00:00Z", 6, 10, air_temp=20.0)
    hourly = to_hourly(pd.concat([source, source], ignore_index=True))
    assert hourly["air_temp"].tolist() == [20.0]
