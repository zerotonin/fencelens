# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_dashboard_export                               ║
# ║  « six files, no surprises »                                     ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  PNG, SVG and CSV of map and timeline;                           ║
# ║  dotted names and locked folders.                                ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Export: six files, names with dots, a folder that cannot be written."""

from __future__ import annotations

import stat
from pathlib import Path

import pytest

from fencelens.gui.dashboard.export import export_stem, export_view


def test_export_writes_pictures_and_tables(dashboard, tmp_path):
    files = export_view(dashboard, tmp_path / "out" / "view")
    assert sorted(path.name for path in files) == sorted(
        f"view_{part}.{suffix}" for part in ("map", "timeline") for suffix in ("png", "svg", "csv")
    )
    assert all(path.stat().st_size > 0 for path in files)
    assert "<text" in (tmp_path / "out" / "view_map.svg").read_text(encoding="utf-8")


def test_dots_in_the_name_are_kept():
    assert export_stem(Path("trial_2026.12.01")) == Path("trial_2026.12.01")
    assert export_stem(Path("trial_2026.12.01.png")) == Path("trial_2026.12.01")


def test_dotted_names_give_six_distinct_files(dashboard, tmp_path):
    files = export_view(dashboard, export_stem(tmp_path / "trial_2026.12.01"))
    assert len(set(files)) == 6 and all(path.is_file() for path in files)


def test_a_read_only_folder_raises_an_os_error(dashboard, tmp_path):
    folder = tmp_path / "locked"
    folder.mkdir()
    folder.chmod(stat.S_IRUSR | stat.S_IXUSR)
    try:
        with pytest.raises(OSError):
            export_view(dashboard, folder / "view")
    finally:
        folder.chmod(stat.S_IRWXU)
