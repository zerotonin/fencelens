# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_project                                        ║
# ║  « all or nothing »                                              ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Format check, writing a site, reading back.                     ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Project files: creation, format check, writing a site and reading it back."""

from __future__ import annotations

import json
import sqlite3

import pandas as pd
import pytest

from bundles import build_bundle
from fencelens.constants import SCHEMA_VERSION
from fencelens.errors import ProjectFileError
from fencelens.importers.cleanup import clean_bundle
from fencelens.model.project import ImportResult, ProjectFile
from fencelens.model.report import ImportReport
from fencelens.model.site import SiteInfo
from fencelens.model.writer import format_timestamps, ring_to_json


@pytest.fixture
def imported():
    cleaned = clean_bundle(build_bundle())
    report = ImportReport("fake", "2026-06-01T10:00:00.000+00:00", {"fixes": 7}, cleaned.findings)
    return ImportResult(SiteInfo("Demo", "Europe/Berlin", cleaned.centre), cleaned.bundle, report)


@pytest.fixture
def project_path(tmp_path, imported):
    path = tmp_path / "study.fencelens"
    with ProjectFile.open(path) as project:
        project.add_site(imported)
    return path


def test_site_is_stored_with_its_centre(project_path):
    with ProjectFile.open(project_path) as project:
        sites = project.load_table("sites")
    assert sites["name"].tolist() == ["Demo"]
    assert sites["centre_lat"].iloc[0] == pytest.approx(50.0)


def test_every_table_round_trips_its_row_count(project_path, imported):
    with ProjectFile.open(project_path) as project:
        for table in ("animals", "fixes", "cue_events", "fences", "fence_rings"):
            assert len(project.load_table(table)) == len(imported.bundle.table(table)), table
        assert len(project.load_table("source_files")) == len(imported.bundle.source_files)


def test_rows_point_to_their_own_animal_and_source_file(project_path):
    with ProjectFile.open(project_path) as project:
        animals = project.load_table("animals").set_index("animal_id")["label"]
        files = project.load_table("source_files").set_index("file_id")["name"]
        fixes = project.load_table("fixes")
        events = project.load_table("cue_events")
        fences = project.load_table("fences")
    assert set(fixes["animal_id"].map(animals)) == {"a", "b"}
    assert set(fixes["file_id"].map(files)) == {"positions.csv"}
    assert set(events["file_id"].map(files)) == {"events.csv"}
    assert set(fences["file_id"].map(files)) == {"fences.csv"}


def test_times_are_stored_as_utc_text_with_milliseconds(project_path):
    with ProjectFile.open(project_path) as project:
        events = project.load_table("cue_events")
    assert "2026-06-01T08:05:00.000+00:00" in set(events["time"])


def test_missing_values_are_stored_as_null(project_path):
    with ProjectFile.open(project_path) as project:
        events = project.load_table("cue_events")
        animals = project.load_table("animals")
    assert events["lat"].isna().sum() == 2
    assert animals["collar_id"].isna().sum() == 1


def test_rings_are_stored_as_lon_lat_json(project_path):
    with ProjectFile.open(project_path) as project:
        rings = project.load_table("fence_rings")
    border = json.loads(rings.loc[rings["kind"] == "border", "coordinates"].iloc[0])
    assert border[0] == border[-1]
    assert len(border[0]) == 2


def test_rings_with_missing_values_are_never_written_as_invalid_json():
    with pytest.raises(ValueError, match="not JSON compliant"):
        ring_to_json(((10.0, float("nan")),))


def test_reports_are_stored_per_site(project_path, imported):
    with ProjectFile.open(project_path) as project:
        assert project.load_reports() == [(imported.site, imported.report)]


def test_large_tables_are_written_in_chunks_with_progress(tmp_path, imported, monkeypatch):
    monkeypatch.setattr("fencelens.model.writer.WRITE_CHUNK_ROWS", 3)
    calls = []
    with ProjectFile.open(tmp_path / "study.fencelens") as project:
        project.add_site(imported, lambda stage, fraction: calls.append((stage, fraction)))
        assert len(project.load_table("fixes")) == len(imported.bundle.fixes)
    fixes_progress = [fraction for stage, fraction in calls if stage == "write_fixes"]
    assert fixes_progress == pytest.approx([0.0, 3 / 7, 6 / 7, 1.0])
    assert ("write_fences", 1.0) in calls


def test_a_second_site_with_the_same_name_is_refused_and_nothing_is_written(project_path, imported):
    with ProjectFile.open(project_path) as project:
        before = len(project.load_table("fixes"))
        with pytest.raises(ProjectFileError, match="already has a site 'Demo'"):
            project.add_site(imported)
        assert len(project.load_table("fixes")) == before


def test_a_failed_write_is_rolled_back(tmp_path, imported):
    broken = imported.bundle.replace(fixes=imported.bundle.fixes.assign(source="unknown.csv"))
    with ProjectFile.open(tmp_path / "study.fencelens") as project:
        with pytest.raises(ProjectFileError, match="cannot write site"):
            project.add_site(ImportResult(imported.site, broken, imported.report))
        assert project.site_names() == []


def test_unknown_tables_are_refused(project_path):
    with (
        ProjectFile.open(project_path) as project,
        pytest.raises(ValueError, match="unknown table"),
    ):
        project.load_table("sqlite_master")


def test_a_missing_folder_is_named(tmp_path):
    with pytest.raises(ProjectFileError, match="the folder 'nowhere' does not exist"):
        ProjectFile.open(tmp_path / "nowhere" / "study.fencelens")


def test_other_sqlite_files_are_refused(tmp_path):
    path = tmp_path / "other.fencelens"
    sqlite3.connect(path).execute("CREATE TABLE x (a)").connection.close()
    with pytest.raises(ProjectFileError, match="not a fencelens project"):
        ProjectFile.open(path)


def test_files_that_are_not_databases_are_refused(tmp_path):
    path = tmp_path / "bytes.fencelens"
    path.write_bytes(b"not a database at all, just bytes" * 10)
    with pytest.raises(ProjectFileError, match="bytes.fencelens is not a fencelens project"):
        ProjectFile.open(path)


def test_other_project_formats_are_refused(project_path):
    connection = sqlite3.connect(project_path)
    with connection:
        connection.execute("UPDATE meta SET value = '99' WHERE key = 'schema_version'")
    connection.close()
    with pytest.raises(
        ProjectFileError, match=f"format 99; this fencelens reads format {SCHEMA_VERSION}"
    ):
        ProjectFile.open(project_path)


def test_format_timestamps_converts_other_zones():
    times = pd.Series(pd.to_datetime(["2026-06-01T12:00:00.5+02:00"], utc=True))
    assert format_timestamps(times.dt.tz_convert("Europe/Berlin")) == [
        "2026-06-01T10:00:00.500+00:00"
    ]
