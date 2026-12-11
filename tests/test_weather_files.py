# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_weather_files                                  ║
# ║  « units, zones and preset errors »                              ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Logger files through presets.                                   ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Weather files through presets: units, local times, preset errors."""

from __future__ import annotations

import json

import pandas as pd
import pytest

from fencelens.errors import ImportFormatError
from fencelens.weather.file_preset import load_weather_preset, parse_weather_preset
from fencelens.weather.files import read_weather_files
from fencelens.weather.units import convert

PRESET = {
    "name": "Farm logger",
    "columns": {"time": "TIMESTAMP", "air_temp": "T_K", "rel_humidity": "RH", "sunshine": "Sun"},
    "units": {"air_temp": "K", "rel_humidity": "fraction", "sunshine": "h"},
    "time_zone": "Etc/GMT-1",
    "time_format": "%Y-%m-%d %H:%M:%S",
    "licence": "own measurements",
    "attribution": "Farm weather station",
}
LOGGER = (
    "TIMESTAMP,T_K,RH,Sun,Battery\n"
    "2026-06-01 10:00:00,288.15,0.8,0.1,12.6\n"
    "2026-06-01 10:15:00,289.15,0.75,,12.6\n"
    "2026-06-01 10:30:00,290.15,0.7,0.25,12.5\n"
)


@pytest.fixture
def logger_file(tmp_path):
    path = tmp_path / "logger.csv"
    path.write_text(LOGGER, encoding="utf-8")
    return path


def test_logger_values_are_converted_to_shared_units(logger_file):
    bundle = read_weather_files([logger_file], parse_weather_preset(PRESET))
    table = bundle.table
    assert table["air_temp"].tolist() == pytest.approx([15.0, 16.0, 17.0])
    assert table["rel_humidity"].tolist() == pytest.approx([80.0, 75.0, 70.0])
    assert table["sunshine"].tolist()[::2] == pytest.approx([6.0, 15.0])
    assert table["wind_speed"].isna().all()


def test_local_logger_times_become_utc_and_the_interval_is_inferred(logger_file):
    bundle = read_weather_files([logger_file], parse_weather_preset(PRESET))
    assert bundle.table["time"].iloc[0] == pd.Timestamp("2026-06-01T09:00Z")
    assert bundle.source.interval_minutes == 15
    assert (bundle.source.label, bundle.source.licence) == ("logger.csv", "own measurements")


def test_times_with_offsets_need_no_zone(tmp_path):
    path = tmp_path / "w.csv"
    path.write_text(
        "t,temp\n2026-06-01T10:00:00+02:00,15\n2026-06-01T11:00:00+02:00,16\n", encoding="utf-8"
    )
    preset = parse_weather_preset({"columns": {"time": "t", "air_temp": "temp"}})
    bundle = read_weather_files([path], preset)
    assert bundle.table["time"].iloc[0] == pd.Timestamp("2026-06-01T08:00Z")
    assert bundle.source.interval_minutes == 60
    assert bundle.source.licence.startswith("unknown")


def test_several_files_are_joined_and_overlaps_dropped(tmp_path, logger_file):
    second = tmp_path / "logger2.csv"
    second.write_text(LOGGER.replace("10:00:00", "10:45:00"), encoding="utf-8")
    bundle = read_weather_files([second, logger_file], parse_weather_preset(PRESET))
    assert len(bundle.table) == 4
    assert bundle.source.label == "logger.csv, logger2.csv"


def test_repeated_times_with_other_values_are_reported(tmp_path):
    path = tmp_path / "w.csv"
    path.write_text(
        "t,temp\n2026-06-01T10:00Z,15\n2026-06-01T10:00Z,16\n2026-06-01T10:10Z,16\n"
        "2026-06-01T10:10Z,16\n",
        encoding="utf-8",
    )
    preset = parse_weather_preset({"columns": {"time": "t", "air_temp": "temp"}})
    bundle = read_weather_files([path], preset)
    assert bundle.table["air_temp"].tolist() == [15.0, 16.0]
    (finding,) = bundle.findings
    assert (finding.code, finding.count) == ("conflicting_times", 1)
    assert finding.examples == ({"time_at": "2026-06-01T10:00:00.000+00:00"},)


def test_semicolon_files_get_a_hint(tmp_path):
    path = tmp_path / "w.csv"
    path.write_text("t;temp\n2026-06-01T10:00Z;15\n", encoding="utf-8")
    preset = parse_weather_preset({"columns": {"time": "t", "air_temp": "temp"}})
    with pytest.raises(ImportFormatError, match="separate columns with ';'"):
        read_weather_files([path], preset)


def test_a_single_row_is_refused(tmp_path):
    path = tmp_path / "w.csv"
    path.write_text("t,temp\n2026-06-01T10:00:00Z,15\n", encoding="utf-8")
    preset = parse_weather_preset({"columns": {"time": "t", "air_temp": "temp"}})
    with pytest.raises(ImportFormatError, match="two rows"):
        read_weather_files([path], preset)


def test_bad_numbers_name_the_file(tmp_path):
    path = tmp_path / "w.csv"
    path.write_text(
        "t,temp\n2026-06-01T10:00:00Z,15\n2026-06-01T11:00:00Z,warm\n", encoding="utf-8"
    )
    preset = parse_weather_preset({"columns": {"time": "t", "air_temp": "temp"}})
    with pytest.raises(ImportFormatError, match="w.csv"):
        read_weather_files([path], preset)


def test_presets_load_from_json(tmp_path):
    path = tmp_path / "logger.json"
    path.write_text(json.dumps(PRESET), encoding="utf-8")
    assert load_weather_preset(path).name == "Farm logger"


def test_unreadable_presets_name_the_file(tmp_path):
    path = tmp_path / "broken.json"
    path.write_text("{", encoding="utf-8")
    with pytest.raises(ImportFormatError, match="broken.json"):
        load_weather_preset(path)
    path.write_text('{"columns": {"air_temp": "T"}}', encoding="utf-8")
    with pytest.raises(ImportFormatError, match="broken.json.*'time'"):
        load_weather_preset(path)


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        ({"extra": 1}, "unknown keys"),
        ({"columns": "T"}, "'columns' must be an object"),
        ({"columns": {"time": "t"}}, "at least one weather variable"),
        ({"columns": {"time": "t", "temperature": "T"}}, "unknown variables"),
        ({"columns": {"time": "t", "air_temp": ""}}, "must be text"),
        ({"units": {"wind_speed": "km/h"}}, "does not map"),
        ({"units": {"time": "s"}}, "'time', which has no unit"),
        ({"units": {"air_temp": "Réaumur"}}, "unit 'Réaumur'"),
        ({"time_zone": "Mars/Base"}, "unknown time zone"),
        ({"time_zone": None}, "without %z needs a 'time_zone'"),
        ({"name": 3}, "'name' must be text"),
        ({"time_label": "middle"}, "'time_label' must be one of"),
    ],
)
def test_preset_errors_name_the_key(change, problem):
    with pytest.raises(ValueError, match=problem):
        parse_weather_preset({**PRESET, **change})


def test_a_preset_must_be_an_object():
    with pytest.raises(ValueError, match="JSON object"):
        parse_weather_preset([])


@pytest.mark.parametrize(
    ("variable", "unit", "value", "expected"),
    [
        ("air_temp", "°F", 212.0, 100.0),
        ("wind_speed", "km/h", 36.0, 10.0),
        ("pressure", "kPa", 101.3, 1013.0),
        ("pressure", "Pa", 101300.0, 1013.0),
        ("sunshine", "s", 600.0, 10.0),
    ],
)
def test_unit_conversions(variable, unit, value, expected):
    assert convert(pd.Series([value]), variable, unit)[0] == pytest.approx(expected)


def test_a_logger_year_in_local_time_crosses_two_autumn_nights(tmp_path):
    rows = ["t,temp"]
    for year in (2025, 2026):
        day = "10-26" if year == 2025 else "10-25"
        rows += [f"{year}-{day} 02:00,1", f"{year}-{day} 02:30,2", f"{year}-{day} 02:00,3"]
        rows += [f"{year}-{day} 02:30,4", f"{year}-{day} 03:00,5"]
    path = tmp_path / "w.csv"
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    preset = parse_weather_preset(
        {"columns": {"time": "t", "air_temp": "temp"}, "time_zone": "Europe/Berlin"}
    )
    times = read_weather_files([path], preset).table["time"]
    assert times.iloc[:5].tolist() == list(
        pd.date_range("2025-10-26T00:00Z", periods=5, freq="30min", tz="UTC")
    )
    assert times.is_unique and len(times) == 10


def test_start_labelled_logger_times_are_moved_to_the_interval_end(logger_file):
    preset = parse_weather_preset({**PRESET, "time_label": "start"})
    bundle = read_weather_files([logger_file], preset)
    assert bundle.table["time"].iloc[0] == pd.Timestamp("2026-06-01T09:15Z")


def test_the_preset_is_kept_with_the_source(logger_file):
    bundle = read_weather_files([logger_file], parse_weather_preset(PRESET))
    assert bundle.source.request.startswith("weather preset: ")
    assert json.loads(bundle.source.request.split(": ", 1)[1])["time_zone"] == "Etc/GMT-1"
