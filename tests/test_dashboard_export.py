# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_dashboard_export                               ║
# ║  « six files, no surprises »                                     ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  PNG, SVG and CSV of map and timeline;                           ║
# ║  dotted names and unwritable targets.                            ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Export: six files, names with dots, targets that cannot be written."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from fencelens.gui.dashboard import export
from fencelens.gui.dashboard.export import export_stem, export_view
from fencelens.i18n import TextCatalog


def test_export_writes_pictures_and_tables(dashboard, tmp_path):
    files = export_view(dashboard, tmp_path / "out" / "view")
    assert sorted(path.name for path in files) == sorted(
        f"view_{part}.{suffix}" for part in ("map", "timeline") for suffix in ("png", "svg", "csv")
    )
    assert all(path.stat().st_size > 0 for path in files)
    assert "<text" in (tmp_path / "out" / "view_map.svg").read_text(encoding="utf-8")


def test_without_timeline_plots_the_timeline_is_a_table_only(dashboard, tmp_path):
    dashboard.show_timeline_rows([])
    files = export_view(dashboard, tmp_path / "view")
    assert sorted(path.name for path in files) == [
        "view_map.csv",
        "view_map.png",
        "view_map.svg",
        "view_timeline.csv",
    ]


def test_dots_in_the_name_are_kept():
    assert export_stem(Path("trial_2026.12.01")) == Path("trial_2026.12.01")
    assert export_stem(Path("trial_2026.12.01.png")) == Path("trial_2026.12.01")


def test_dotted_names_give_six_distinct_files(dashboard, tmp_path):
    files = export_view(dashboard, export_stem(tmp_path / "trial_2026.12.01"))
    assert len(set(files)) == 6 and all(path.is_file() for path in files)


def test_a_folder_that_cannot_be_made_raises_an_os_error(dashboard, tmp_path):
    taken = tmp_path / "taken"
    taken.write_text("a file, not a folder", encoding="utf-8")
    with pytest.raises(OSError):
        export_view(dashboard, taken / "view")


def test_a_picture_qt_did_not_write_raises_an_os_error(dashboard, tmp_path, monkeypatch):
    monkeypatch.setattr(export, "save_png", lambda *_args: None)
    with pytest.raises(OSError, match="view_map.png could not be written"):
        export_view(dashboard, tmp_path / "view")


def test_tables_keep_decimal_points_whatever_the_language(dashboard, tmp_path):
    dashboard.set_texts(TextCatalog.load("de"))
    try:
        export_view(dashboard, tmp_path / "view")
    finally:
        dashboard.set_texts(TextCatalog.load("en"))
    for part in ("map", "timeline"):
        cells = pd.read_csv(tmp_path / f"view_{part}.csv", dtype=str).stack()
        assert cells.str.fullmatch(r"-?\d+\.\d+").any(), part
        assert not cells.str.fullmatch(r"-?\d+,\d+").any(), part
