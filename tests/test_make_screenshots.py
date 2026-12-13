# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_make_screenshots                               ║
# ║  « the script still takes pictures »                             ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Renders every picture of the demo into a                        ║
# ║  temporary folder; refuses a foreign checkout.                   ║
# ╚══════════════════════════════════════════════════════════════════╝
"""The screenshot script still runs, and only writes into its own checkout."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtGui import QImage

import make_screenshots
from fencelens.demo import build_demo_project


def test_every_picture_is_written_and_the_overview_is_the_whole_window(qapp, tmp_path):
    project = tmp_path / "demo.fencelens"
    build_demo_project(project)
    written = make_screenshots.render_pictures(project, "en", tmp_path / "help")
    assert written == [tmp_path / "help" / name for name in make_screenshots.PICTURES]
    overview = QImage(str(tmp_path / "help" / "images" / "overview.png"))
    assert (overview.width(), overview.height()) == make_screenshots.WINDOW_SIZE


def test_the_window_downloads_no_map_tiles(qapp, tmp_path):
    project = tmp_path / "demo.fencelens"
    build_demo_project(project)
    with make_screenshots.demo_window(project, "en") as window:
        assert not window.session.is_background_on
        assert window.dashboard.view.labels[window.dashboard.selected] == make_screenshots.ANIMAL


def test_another_checkout_is_refused(monkeypatch, tmp_path):
    monkeypatch.setattr(make_screenshots, "HELP_DIR", tmp_path / "src" / "fencelens" / "x" / "help")
    with pytest.raises(SystemExit, match="PYTHONPATH=src"):
        make_screenshots.check_checkout()


def test_this_checkout_is_accepted():
    assert Path(make_screenshots.HELP_DIR).resolve() == make_screenshots.CHECKOUT_HELP_DIR
    make_screenshots.check_checkout()
