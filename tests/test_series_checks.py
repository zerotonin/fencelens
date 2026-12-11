# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_series_checks                                  ║
# ║  « every finding once »                                          ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Shared weather checks and the hand-over                         ║
# ║  validation.                                                     ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Shared checks for every weather and space-weather series."""

from __future__ import annotations

import dataclasses

import numpy as np
import pandas as pd
import pytest

from fencelens.model.series import WEATHER_COLUMNS, SeriesBundle, validate_series
from fencelens.model.series_checks import prepare_space_weather, prepare_weather
from series_data import START, space_weather_bundle, weather_bundle

PERIOD = (START, START + pd.Timedelta(minutes=50))


def findings(series):
    return {finding.code: finding for finding in series.report.findings}


def with_table(bundle, **changes):
    table = bundle.table.copy()
    for column, values in changes.items():
        table[column] = np.asarray(values, dtype=float) if np.ndim(values) else float(values)
    return dataclasses.replace(bundle, table=table)


def test_a_clean_series_has_nothing_to_report():
    series = prepare_weather(weather_bundle(), PERIOD)
    assert series.report.findings == ()
    assert series.report.row_counts["series_rows"] == 6
    assert series.report.importer == "Test station"


def test_impossible_values_are_cleared_and_counted_per_variable():
    bundle = with_table(
        weather_bundle(), air_temp=[15, 99, 16, 17, -80, 18], rel_humidity=[50, 50, 50, 50, 50, 120]
    )
    series = prepare_weather(bundle, PERIOD)
    found = findings(series)["impossible_values"]
    assert found.is_removal and found.count == 3
    assert found.examples == (
        {"variable": "air_temp", "values": 2},
        {"variable": "rel_humidity", "values": 1},
    )
    assert series.bundle.table["air_temp"].isna().sum() == 2
    assert len(series.bundle.table) == 6
    assert series.report.row_counts["air_temp"] == 4


def test_sunshine_may_not_exceed_the_interval():
    bundle = with_table(weather_bundle(minutes=10), sunshine=[10, 11, 0, 0, 0, 0])
    assert findings(prepare_weather(bundle, PERIOD))["impossible_values"].count == 1


def test_a_far_station_is_reported():
    bundle = weather_bundle()
    bundle = dataclasses.replace(
        bundle, source=dataclasses.replace(bundle.source, distance_km=42.04)
    )
    found = findings(prepare_weather(bundle, PERIOD))["far_station"]
    assert found.params == {"km": 30.0, "distance": 42.0}


def test_empty_variables_are_reported():
    bundle = with_table(weather_bundle(), sunshine=np.nan, pressure=np.nan)
    found = findings(prepare_weather(bundle, PERIOD))["empty_variables"]
    assert [e["variable"] for e in found.examples] == ["pressure", "sunshine"]


def test_a_hole_in_one_variable_is_a_gap():
    bundle = with_table(weather_bundle(rows=6), wind_speed=[1, np.nan, np.nan, np.nan, 1, 1])
    found = findings(prepare_weather(bundle, PERIOD))["series_gaps"]
    assert found.count == 1 and found.params == {"minutes": 20}
    (example,) = found.examples
    assert example["variable"] == "wind_speed"
    assert example["hours"] == pytest.approx(0.7)
    assert example["start_at"] == "2026-06-01T08:00:00.000+00:00"


def test_gaps_are_counted_per_variable_longest_first():
    holes = dict.fromkeys(WEATHER_COLUMNS[1:], [1, np.nan, np.nan, np.nan, 1, 1])
    holes["air_temp"] = [1, np.nan, np.nan, np.nan, np.nan, 1]
    holes["pressure"] = [1010, np.nan, np.nan, np.nan, 1010, 1010]
    found = findings(prepare_weather(with_table(weather_bundle(), **holes), PERIOD))["series_gaps"]
    assert found.count == 7
    assert found.examples[0]["variable"] == "air_temp"
    assert len(found.examples) == 5


def test_a_variable_ending_early_leaves_part_of_the_period_uncovered():
    bundle = with_table(weather_bundle(), sunshine=[1, 1, np.nan, np.nan, np.nan, np.nan])
    found = findings(prepare_weather(bundle, PERIOD))["uncovered_period"]
    assert found.examples == (
        {
            "variable": "sunshine",
            "start_at": "2026-06-01T08:10:00.000+00:00",
            "end_at": "2026-06-01T08:50:00.000+00:00",
        },
    )


def test_parts_of_the_period_without_values_are_reported():
    period = (START - pd.Timedelta(hours=3), START + pd.Timedelta(hours=5))
    found = findings(prepare_weather(weather_bundle(), period))["uncovered_period"]
    assert found.count == 14
    assert found.examples[0]["end_at"] == "2026-06-01T08:00:00.000+00:00"


def test_a_series_without_any_value_covers_nothing():
    bundle = with_table(weather_bundle(), **dict.fromkeys(WEATHER_COLUMNS[1:], np.nan))
    found = findings(prepare_weather(bundle, PERIOD))["uncovered_period"]
    assert found.count == 1
    assert found.examples[0]["variable"] == "all"


def test_provider_findings_are_kept():
    from fencelens.model.report import Finding

    bundle = dataclasses.replace(
        weather_bundle(),
        findings=(
            Finding(
                "station_lacks_variables",
                1,
                ({"variable": "sunshine", "station": "x", "distance": 1.0},),
            ),
        ),
    )
    assert "station_lacks_variables" in findings(prepare_weather(bundle, PERIOD))


def test_space_weather_limits_apply():
    bundle = with_table(space_weather_bundle(), kp=[1, 10, 1, 1])
    series = prepare_space_weather(bundle, (START, START + pd.Timedelta(minutes=90)))
    assert findings(series)["impossible_values"].examples == ({"variable": "kp", "values": 1},)


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        (lambda t: t.drop(columns="sunshine"), "series columns"),
        (lambda t: t.assign(time=t["time"].dt.tz_convert("Europe/Berlin")), "UTC"),
        (lambda t: t.iloc[::-1].reset_index(drop=True), "sorted and unique"),
        (lambda t: t.assign(air_temp=t["air_temp"].astype(object)), "floats"),
    ],
)
def test_malformed_series_are_bugs_named_by_validate(change, problem):
    bundle = weather_bundle()
    with pytest.raises(ValueError, match=problem):
        validate_series(SeriesBundle(bundle.source, change(bundle.table)), WEATHER_COLUMNS)


def test_a_non_positive_interval_is_a_bug():
    bundle = weather_bundle()
    bundle = dataclasses.replace(
        bundle, source=dataclasses.replace(bundle.source, interval_minutes=0)
    )
    with pytest.raises(ValueError, match="interval"):
        validate_series(bundle, WEATHER_COLUMNS)


def test_station_pressure_at_high_pastures_is_kept():
    bundle = with_table(weather_bundle(), pressure=[780.0, 700.0, 600.0, 540.0, 499.0, 1010.0])
    found = findings(prepare_weather(bundle, PERIOD))["impossible_values"]
    assert found.examples == ({"variable": "pressure", "values": 1},)
