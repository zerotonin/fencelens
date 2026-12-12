# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_project_series                                 ║
# ║  « primary, remove, round trip »                                 ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Weather and space weather in the project                        ║
# ║  file.                                                           ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Weather and space weather in the project file."""

from __future__ import annotations

import sqlite3

import pandas as pd
import pytest

from fencelens.constants import SCHEMA_VERSION
from fencelens.errors import ProjectFileError
from fencelens.model.project import ProjectFile
from fencelens.model.series_checks import prepare_space_weather, prepare_weather
from fencelens.model.series_store import load_series
from series_data import START, space_weather_bundle, weather_bundle

PERIOD = (START, START + pd.Timedelta(hours=1))


def weather(label="Station A"):
    return prepare_weather(weather_bundle(label), PERIOD)


def test_the_first_source_becomes_primary(project_path):
    with ProjectFile.open(project_path) as project:
        project.add_weather("Demo", weather("A"))
        project.add_weather("Demo", weather("B"))
        sources = project.weather_sources()
        assert sources[["label", "is_primary", "rows"]].values.tolist() == [
            ["A", 1, 6],
            ["B", 0, 6],
        ]
        assert sources["distance_km"].tolist() == [2.0, 2.0]


def test_weather_round_trips_with_utc_times(project_path):
    series = weather()
    with ProjectFile.open(project_path) as project:
        project.add_weather("Demo", series)
        loaded = project.load_weather("Demo")
    pd.testing.assert_frame_equal(loaded, series.bundle.table, check_dtype=False)
    assert str(loaded["time"].dt.tz) == "UTC"


def test_primary_can_be_switched_and_any_source_loaded(project_path):
    with ProjectFile.open(project_path) as project:
        project.add_weather("Demo", weather("A"))
        b = weather("B")
        b.bundle.table["air_temp"] = 30.0
        project.add_weather("Demo", b)
        project.set_primary_weather("Demo", "B")
        assert project.load_weather("Demo")["air_temp"].iloc[0] == 30.0
        assert project.load_weather("Demo", "A")["air_temp"].iloc[0] == 15.0


def test_removing_the_primary_passes_it_on(project_path):
    with ProjectFile.open(project_path) as project:
        project.add_weather("Demo", weather("A"))
        project.add_weather("Demo", weather("B"))
        project.remove_weather("Demo", "A")
        sources = project.weather_sources()
        assert sources[["label", "is_primary"]].values.tolist() == [["B", 1]]
        assert project._connection.execute("SELECT COUNT(*) FROM weather").fetchone() == (6,)


def test_a_site_without_weather_loads_empty(project_path):
    with ProjectFile.open(project_path) as project:
        assert project.load_weather("Demo").empty


@pytest.mark.parametrize(
    ("action", "problem"),
    [
        (lambda p: p.add_weather("Demo", weather()), "already has weather .*remove it first"),
        (lambda p: p.add_weather("Elsewhere", weather()), "Elsewhere.*Demo"),
        (lambda p: p.set_primary_weather("Demo", "Nope"), "no weather from 'Nope'"),
        (lambda p: p.remove_weather("Demo", "Nope"), "no weather from 'Nope'"),
        (
            lambda p: p.add_space_weather(prepare_space_weather(space_weather_bundle(), PERIOD)),
            "already has space weather",
        ),
    ],
)
def test_mistakes_are_named(project_path, action, problem):
    with ProjectFile.open(project_path) as project:
        project.add_weather("Demo", weather())
        project.add_space_weather(prepare_space_weather(space_weather_bundle(), PERIOD))
        with pytest.raises(ProjectFileError, match=problem):
            action(project)


def test_space_weather_sources_fill_each_others_missing_values(project_path):
    only_hp30 = space_weather_bundle("csv")
    only_hp30.table[["ap30", "kp"]] = float("nan")
    full = space_weather_bundle("gfz")
    full.table["hp30"] = 9.0
    with ProjectFile.open(project_path) as project:
        project.add_space_weather(prepare_space_weather(only_hp30, PERIOD))
        project.add_space_weather(prepare_space_weather(full, PERIOD))
        table = project.load_space_weather()
    assert table["hp30"].tolist() == [1.0] * 4
    assert table["kp"].tolist() == [1.0] * 4


def test_only_series_tables_can_be_loaded(project_path):
    with ProjectFile.open(project_path) as project, pytest.raises(ValueError, match="not a series"):
        load_series(project._connection, "fixes; DROP TABLE sites", 1)


def test_a_site_without_positions_has_no_study_period(project_path):
    with ProjectFile.open(project_path) as project:
        project._connection.execute("DELETE FROM fixes")
        with pytest.raises(ProjectFileError, match="no positions"):
            project.site_period("Demo")


def test_space_weather_sources_are_joined_and_the_first_wins(project_path):
    first = prepare_space_weather(space_weather_bundle("one"), PERIOD)
    later = space_weather_bundle("two", START + pd.Timedelta(hours=1))
    later.table["hp30"] = 5.0
    with ProjectFile.open(project_path) as project:
        project.add_space_weather(first)
        project.add_space_weather(prepare_space_weather(later, PERIOD))
        table = project.load_space_weather()
    assert len(table) == 6
    assert table["hp30"].tolist() == [1.0] * 4 + [5.0] * 2


def test_series_reports_are_kept(project_path):
    with ProjectFile.open(project_path) as project:
        project.add_weather("Demo", weather())
        project.add_space_weather(prepare_space_weather(space_weather_bundle(), PERIOD))
        reports = project.load_series_reports()
    assert len(reports) == 2


def test_periods_come_from_the_fixes(project_path, tmp_path):
    with ProjectFile.open(project_path) as project:
        first, last = project.site_period("Demo")
        assert (first, last) == project.project_period()
        assert first < last
    with (
        ProjectFile.open(tmp_path / "empty.fencelens") as project,
        pytest.raises(ProjectFileError, match="no sites"),
    ):
        project.project_period()


DERIVED = ("fence_periods", "escape_episodes", "daily_measures", "derive_reports")
SERIES = ("weather", "weather_sources", "space_weather", "space_weather_sources")


@pytest.mark.parametrize(("version", "added"), [(2, SERIES + DERIVED), (3, DERIVED)])
def test_an_older_project_is_upgraded_in_place(project_path, version, added):
    with sqlite3.connect(project_path) as connection:
        for table in added:
            connection.execute(f"DROP TABLE {table}")
        connection.execute(f"UPDATE meta SET value = '{version}' WHERE key = 'schema_version'")
    connection.close()
    with ProjectFile.open(project_path) as project:
        project.add_weather("Demo", weather())
        assert len(project.load_table("fixes")) > 0
        version = project._connection.execute(
            "SELECT value FROM meta WHERE key = 'schema_version'"
        ).fetchone()[0]
    assert version == str(SCHEMA_VERSION)


def test_a_failed_upgrade_leaves_the_file_as_it_was(project_path):
    # Format 2 still holding derived tables: the step to format 4 fails late.
    with sqlite3.connect(project_path) as connection:
        for table in SERIES:
            connection.execute(f"DROP TABLE {table}")
        connection.execute("UPDATE meta SET value = '2' WHERE key = 'schema_version'")
    connection.close()
    with pytest.raises(ProjectFileError):
        ProjectFile.open(project_path)
    with sqlite3.connect(project_path) as connection:
        tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master")}
        version = connection.execute("SELECT value FROM meta").fetchone()[0]
    connection.close()
    assert "weather" not in tables and version == "2"


def test_space_weather_sources_are_listed_and_removed(project_path):
    with ProjectFile.open(project_path) as project:
        project.add_space_weather(prepare_space_weather(space_weather_bundle("one"), PERIOD))
        assert project.space_weather_sources()[["label", "rows"]].values.tolist() == [["one", 4]]
        project.remove_space_weather("one")
        assert project.space_weather_sources().empty
        assert project.load_space_weather().empty
        with pytest.raises(ProjectFileError, match="no space weather from 'one'"):
            project.remove_space_weather("one")
