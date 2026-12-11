# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_cli                                            ║
# ║  « exit codes and messages »                                     ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Import, report and their failures.                              ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Command-line import and report."""

from __future__ import annotations

import sqlite3

import pytest

from bundles import write_fake_files
from conftest import VENDOR_FIXTURES
from fencelens.cli.common import EXIT_FAILURE
from fencelens.cli.data import main_import, main_report


@pytest.fixture
def project(tmp_path):
    return tmp_path / "study.fencelens"


@pytest.fixture
def files(tmp_path, fake_importer):
    folder = tmp_path / "export"
    folder.mkdir()
    return write_fake_files(folder)


def import_demo(project, files, *extra):
    return main_import(["--project", str(project), "--site", "Demo", *extra, *map(str, files)])


def test_import_then_report_in_german(project, files, capsys):
    assert import_demo(project, files, "--language", "en") == 0
    assert "Import report: Demo" in capsys.readouterr().out
    assert main_report([str(project), "--language", "de"]) == 0
    assert "Importbericht: Demo" in capsys.readouterr().out


def test_importing_a_site_twice_fails_with_a_message(project, files, capsys):
    import_demo(project, files)
    capsys.readouterr()
    assert import_demo(project, files) == EXIT_FAILURE
    assert "already has a site 'Demo'" in capsys.readouterr().out
    assert project.exists()


def test_unknown_time_zone_fails_with_a_message(project, files, capsys):
    assert import_demo(project, files, "--time-zone", "Mars/Olympus") == EXIT_FAILURE
    assert "unknown time zone 'Mars/Olympus'" in capsys.readouterr().out
    assert not project.exists()


def test_a_failed_import_leaves_no_new_project_file(project, files, capsys):
    files[0].unlink()
    assert import_demo(project, files) == EXIT_FAILURE
    assert f"{files[0].name}: file does not exist" in capsys.readouterr().out
    assert not project.exists()


def test_a_failed_write_removes_the_new_project_file(project, files, monkeypatch, capsys):
    def fail(*_args):
        raise sqlite3.OperationalError("disk full")

    monkeypatch.setattr("fencelens.model.writer.BundleWriter.write", fail)
    assert import_demo(project, files) == EXIT_FAILURE
    assert "disk full" in capsys.readouterr().out
    assert not project.exists()


def test_an_unexpected_error_still_removes_the_new_project_file(project, files, monkeypatch):
    def fail(*_args):
        raise RuntimeError("bug")

    monkeypatch.setattr("fencelens.model.writer.BundleWriter.write", fail)
    with pytest.raises(RuntimeError, match="bug"):
        import_demo(project, files)
    assert not project.exists()


def test_patterns_are_expanded_for_shells_that_do_not(project, files):
    assert import_demo(project, [files[0].parent / "*.fake"]) == 0


def test_a_missing_project_folder_fails_with_a_message(tmp_path, files, capsys):
    assert import_demo(tmp_path / "nowhere" / "study.fencelens", files) == EXIT_FAILURE
    assert "'nowhere' does not exist" in capsys.readouterr().out


def test_file_names_with_brackets_are_printed_as_they_are(project, tmp_path, fake_importer, capsys):
    odd = tmp_path / "notes [b].csv"
    assert import_demo(project, [odd]) == EXIT_FAILURE
    assert "notes [b].csv" in capsys.readouterr().out


def test_project_files_need_the_fencelens_suffix(tmp_path, files):
    with pytest.raises(SystemExit):
        import_demo(tmp_path / "study.db", files)


def test_report_of_a_missing_or_foreign_file_fails_with_a_message(tmp_path, capsys):
    assert main_report([str(tmp_path / "missing.fencelens")]) == EXIT_FAILURE
    foreign = tmp_path / "foreign.fencelens"
    foreign.write_bytes(b"not a database at all, just bytes" * 10)
    assert main_report([str(foreign)]) == EXIT_FAILURE
    assert "foreign.fencelens" in capsys.readouterr().out


def test_a_mapping_selects_the_generic_importer(project, capsys):
    folder = VENDOR_FIXTURES / "generic_csv"
    files = [folder / "positionen.csv", folder / "signale.csv"]
    assert (
        import_demo(project, files, "--mapping", str(folder / "mapping.json"), "--language", "en")
        == 0
    )
    assert "(generic_csv," in capsys.readouterr().out


def test_a_broken_mapping_fails_with_a_message(project, tmp_path, capsys):
    mapping = tmp_path / "bad.json"
    mapping.write_text("{}", encoding="utf-8")
    assert import_demo(project, [mapping], "--mapping", str(mapping)) == EXIT_FAILURE
    assert "bad.json: a column mapping needs a 'fixes' section" in capsys.readouterr().out
    assert not project.exists()
