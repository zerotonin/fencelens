# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_window_project                                 ║
# ║  « open, ask, load, show »                                       ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  The window with a project: the derive                           ║
# ║  question, stale loads, tile consent, export.                    ║
# ╚══════════════════════════════════════════════════════════════════╝
"""The window with a project: derive question, stale loads, tiles, export."""

from __future__ import annotations

import shutil
import stat
from dataclasses import replace

import pytest
from PySide6.QtWidgets import QFileDialog

from fencelens.gui import site_session
from fencelens.gui.site_session import TileBatch, read_sites
from fencelens.model.project import ProjectFile
from fencelens.playback.tiles import Tile
from playback_data import build_view
from qt_helpers import make_png, wait_for_jobs


@pytest.fixture
def two_sites(project_path, imported):
    """The project with a second, underived site 'Other'."""
    other = replace(imported, site=replace(imported.site, name="Other"))
    with ProjectFile.open(project_path) as project:
        project.add_site(other)
    return project_path


@pytest.fixture
def tiles_online(window, monkeypatch, tmp_path):
    """Map background on; downloads come from a fake server into a temporary cache."""
    monkeypatch.setattr(site_session, "tile_cache_dir", lambda: tmp_path / "tiles")
    calls = []
    monkeypatch.setattr(
        "fencelens.playback.tiles.fetch_bytes", lambda url: calls.append(url) or make_png()
    )
    window._actions["menu.view.tiles"].setChecked(True)
    return calls


def test_opening_a_project_asks_before_deriving_and_shows_the_site(window, project_path, answers):
    window.open_project(project_path)
    wait_for_jobs()
    assert len(answers.questions) == 1 and "Demo" in answers.questions[0]
    assert window.dashboard is not None and window.dashboard.view.site.name == "Demo"
    assert window._stack.currentWidget() is window.dashboard
    assert read_sites(project_path) == {"Demo": True}


def test_declining_to_derive_asks_once_and_changes_nothing(window, two_sites, answers):
    answers.replies.append(False)
    window.open_project(two_sites, site="Other")
    wait_for_jobs()
    assert len(answers.questions) == 1
    assert window.dashboard is None and read_sites(two_sites) == {"Demo": False, "Other": False}


def test_declining_keeps_the_picker_on_the_site_shown(window, two_sites, answers):
    window.open_project(two_sites)
    wait_for_jobs()
    answers.replies.append(False)
    window.site_box.setCurrentText("Other")
    assert window.site_box.currentText() == "Demo" == window.dashboard.view.site.name


def test_broken_or_missing_project_files_are_reported(window, tmp_path, answers):
    broken = tmp_path / "broken.fencelens"
    broken.write_text("not a database", encoding="utf-8")
    window.open_project(broken)
    missing = tmp_path / "gone.fencelens"
    window.open_project(missing)
    assert "broken.fencelens" in answers.warnings[0] and "gone.fencelens" in answers.warnings[1]
    assert window.project_path is None and not missing.exists()


def test_a_project_opened_during_a_load_wins(window, project_path, tmp_path, answers):
    second = tmp_path / "second.fencelens"
    shutil.copy(project_path, second)
    shown = []
    window.session.loaded.connect(lambda request, _view: shown.append(request.project))
    window.open_project(project_path)
    window.open_project(second)
    wait_for_jobs(4)
    assert shown == [second] and window.project_path == second
    assert window.dashboard is not None and window._derived == {"Demo": True}


def test_tile_consent_is_asked_per_site(window, two_sites, answers, tiles_online, tmp_path):
    window.open_project(two_sites)
    wait_for_jobs(3)
    assert tiles_online and window.dashboard.map.n_tiles == len(tiles_online)
    assert sum("map background" in question for question in answers.questions) == 1
    # Both sites share the tiles; empty the cache so the second site needs downloads.
    shutil.rmtree(tmp_path / "tiles")
    window.site_box.setCurrentText("Other")
    wait_for_jobs(3)
    consent = [question for question in answers.questions if "map background" in question]
    assert len(consent) == 2 and "Other" in consent[1] and "IP address" in consent[1]


def test_declined_tiles_are_not_downloaded(window, project_path, answers, tiles_online):
    answers.replies += [True, False]
    window.open_project(project_path)
    wait_for_jobs(3)
    assert tiles_online == [] and window.dashboard.map.n_tiles == 0


def test_switching_the_background_off_removes_it(window, project_path, answers, tiles_online):
    window.open_project(project_path)
    wait_for_jobs(3)
    assert window.dashboard.map.n_tiles
    window._actions["menu.view.tiles"].setChecked(False)
    assert window.dashboard.map.n_tiles == 0 and not window.session.is_background_on


def test_tiles_of_another_view_are_not_drawn(window, project_path, answers, tmp_path):
    window.open_project(project_path)
    wait_for_jobs()
    path = tmp_path / "tile.png"
    path.write_bytes(make_png())
    window._on_tiles_ready(TileBatch(build_view(), [(Tile(17, 1, 1, (0, 1, 0, 1)), path)]))
    assert window.dashboard.map.n_tiles == 0


def test_a_refused_tile_download_is_reported(window, project_path, answers, monkeypatch, tmp_path):
    monkeypatch.setattr(site_session, "tile_cache_dir", lambda: tmp_path / "tiles")
    monkeypatch.setattr("fencelens.playback.tiles.fetch_bytes", lambda _url: b"<html>")
    window.session.set_background(True)
    window.open_project(project_path)
    wait_for_jobs(3)
    assert window.dashboard.map.n_tiles == 0 and not answers.warnings
    message = window.statusBar().currentMessage()
    assert "could not be downloaded" in message and "tile.openstreetmap.org" in message


def test_export_problems_are_shown_not_raised(window, project_path, answers, monkeypatch, tmp_path):
    window.open_project(project_path)
    wait_for_jobs()
    folder = tmp_path / "locked"
    folder.mkdir()
    folder.chmod(stat.S_IRUSR | stat.S_IXUSR)
    chosen = (str(folder / "view"), "")
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_args, **_kw: chosen)
    try:
        window._export()
    finally:
        folder.chmod(stat.S_IRWXU)
    assert answers.warnings and "could not be exported" in answers.warnings[0]


def test_an_unknown_site_name_opens_the_first_site(window, project_path, answers):
    window.open_project(project_path, site="Nowhere")
    wait_for_jobs()
    assert window.site_box.currentText() == "Demo" == window.dashboard.view.site.name
