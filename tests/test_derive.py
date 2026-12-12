# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_derive                                         ║
# ║  « from project to daily table »                                 ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Pipeline, storage and the derive report.                        ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Pipeline, storage of derived tables and the derive report."""

from __future__ import annotations

import pandas as pd
import pytest

from fence_data import build_site_inputs
from fencelens.errors import ProjectFileError
from fencelens.i18n import TextCatalog
from fencelens.measures.pipeline import run_derive
from fencelens.model.derived import DerivedSite, validate_derived
from fencelens.model.project import ProjectFile
from fencelens.model.report import render_report


def test_report_counts_and_kind():
    report = run_derive(build_site_inputs()).report
    assert report.kind == "derived"
    assert report.row_counts == {
        "fence_periods": 5,
        "periods_clear": 3,
        "periods_switching": 1,
        "periods_unknown": 1,
        "escape_episodes": 1,
        "animal_days": 8,
    }
    codes = {finding.code for finding in report.findings}
    assert codes == {"unused_fences", "missing_weather"}


def test_derived_tables_are_stored_and_replaced(project_path):
    with ProjectFile.open(project_path) as project:
        for _ in range(2):
            project.store_derived("Demo", run_derive(project.load_site_inputs("Demo")))
        daily = project.load_derived("Demo", "daily_measures")
        periods = project.load_derived("Demo", "fence_periods")
        reports = project.load_derive_reports()
    assert set(daily["label"]) == {"a", "b"} and daily["day"].is_unique is False
    assert len(daily) == len(daily.drop_duplicates(["label", "day"]))
    assert isinstance(periods["candidates"].iloc[0], tuple)
    assert [site.name for site, _ in reports] == ["Demo"]
    lines = render_report(reports[0][1], TextCatalog.load("en"), reports[0][0])
    assert lines[0].startswith("Fence timeline and daily measures: Demo")


def test_only_derived_tables_can_be_loaded(project_path):
    with (
        ProjectFile.open(project_path) as project,
        pytest.raises(ValueError, match="not a derived"),
    ):
        project.load_derived("Demo", "fixes")


def test_a_site_without_positions_cannot_be_derived():
    inputs = build_site_inputs()
    empty = type(inputs)(**{**inputs.__dict__, "fixes": inputs.fixes.iloc[:0]})
    with pytest.raises(ProjectFileError, match="no positions"):
        run_derive(empty)


def test_the_hand_over_checks_columns():
    derived = run_derive(build_site_inputs())
    broken = DerivedSite(
        derived.periods, derived.episodes, derived.daily.drop(columns="pulses"), derived.report
    )
    with pytest.raises(ValueError, match="daily has columns"):
        validate_derived(broken)
    assert isinstance(derived.daily, pd.DataFrame)


def test_storing_into_a_read_only_project_ends_with_a_message(project_path):
    derived = run_derive(build_site_inputs())
    with ProjectFile.open(project_path) as project:
        project._connection.execute("PRAGMA query_only = ON")
        with pytest.raises(ProjectFileError, match="cannot store.*check that the project file is"):
            project.store_derived("Demo", derived)


def test_changed_derived_columns_empty_the_tables_on_opening(project_path):
    with ProjectFile.open(project_path) as project:
        project.store_derived("Demo", run_derive(project.load_site_inputs("Demo")))
        project._connection.execute("ALTER TABLE daily_measures ADD COLUMN retired REAL")
        project._connection.commit()
    with ProjectFile.open(project_path) as project:
        assert project.is_derived_cleared
        assert project.load_derived("Demo", "daily_measures").empty
        assert project.load_derive_reports() == []
    with ProjectFile.open(project_path) as project:
        assert not project.is_derived_cleared


def test_a_locked_project_says_so(project_path):
    import sqlite3

    holder = sqlite3.connect(project_path)
    holder.execute("BEGIN EXCLUSIVE")
    try:
        with pytest.raises(ProjectFileError, match="in use by another program"):
            ProjectFile.open(project_path)
    finally:
        holder.rollback()
        holder.close()
