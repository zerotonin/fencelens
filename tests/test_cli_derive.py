# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_cli_derive                                     ║
# ║  « report and CSV export »                                       ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  fencelens-derive end to end.                                    ║
# ╚══════════════════════════════════════════════════════════════════╝
"""fencelens-derive end to end, with CSV export."""

from __future__ import annotations

import pandas as pd

from fencelens.cli.common import EXIT_FAILURE
from fencelens.cli.data import main_report
from fencelens.cli.derive import build_csv_stems, main_derive


def test_derive_prints_the_report_and_writes_csv(project_path, tmp_path, capsys):
    out = tmp_path / "csv"
    code = main_derive(["--project", str(project_path), "--csv", str(out), "--language", "en"])
    assert code == 0
    printed = capsys.readouterr().out
    assert "Fence timeline and daily measures: Demo" in printed and "Wrote" in printed
    daily = pd.read_csv(out / "Demo_daily.csv")
    assert {"label", "day", "sound_cues", "success_ratio"} <= set(daily.columns)
    periods = pd.read_csv(out / "Demo_fence_periods.csv")
    assert "Ghost; Weide 1" in set(periods["candidates"])
    assert (out / "Demo_escape_episodes.csv").is_file()
    assert main_report([str(project_path), "--language", "de"]) == 0
    assert "Zaunverlauf und Tageswerte: Demo" in capsys.readouterr().out


def test_unknown_sites_and_missing_projects_end_with_a_message(project_path, tmp_path, capsys):
    assert main_derive(["--project", str(project_path), "--site", "Nowhere"]) == EXIT_FAILURE
    assert "no site 'Nowhere'" in capsys.readouterr().out
    missing = tmp_path / "missing.fencelens"
    assert main_derive(["--project", str(missing)]) == EXIT_FAILURE


def test_csv_names_stay_apart_when_site_names_do_not():
    stems = build_csv_stems(["Hill top", "Hill_top", "hill-top", "a/b", "Valley"])
    assert len({stem.casefold() for stem in stems.values()}) == 5
    assert stems["Valley"] == "Valley"


def test_a_csv_target_that_is_a_file_fails_before_deriving(project_path, tmp_path, capsys):
    target = tmp_path / "taken"
    target.write_text("x", encoding="utf-8")
    assert main_derive(["--project", str(project_path), "--csv", str(target)]) == EXIT_FAILURE
    assert "cannot use" in capsys.readouterr().out


def test_a_failing_site_does_not_stop_the_others(project_path, monkeypatch, capsys):
    from fencelens.errors import ProjectFileError

    def fail(inputs):
        raise ProjectFileError("site 'Demo' has no positions")

    monkeypatch.setattr("fencelens.cli.derive.run_derive", fail)
    assert main_derive(["--project", str(project_path)]) == EXIT_FAILURE
    assert "Error: Demo: site 'Demo' has no positions" in capsys.readouterr().out
