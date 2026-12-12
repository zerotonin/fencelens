# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_site_session                                   ║
# ║  « the newest request wins »                                     ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Reading and loading sites, queued loads,                        ║
# ║  per-site tile consent and downloads.                            ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Site session: reading and loading sites, queued loads, map-tile consent."""

from __future__ import annotations

import pytest
from PySide6.QtCore import QObject, QSettings

from fencelens.errors import ProjectFileError
from fencelens.gui import site_session
from fencelens.gui.site_session import (
    SiteRequest,
    SiteSession,
    load_site,
    read_sites,
    site_key,
)
from fencelens.model.project import ProjectFile
from fencelens.playback.load import ensure_derived
from fencelens.playback.tiles import Tile
from qt_helpers import make_png, wait_for_jobs


@pytest.fixture
def session(qapp, tmp_path):
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    parent = QObject()
    made = SiteSession(settings, parent)
    yield made
    wait_for_jobs()
    parent.deleteLater()


def test_read_sites_says_which_are_derived(project_path):
    assert read_sites(project_path) == {"Demo": False}
    with ProjectFile.open(project_path) as project:
        ensure_derived(project, "Demo")
    assert read_sites(project_path) == {"Demo": True}


def test_a_missing_project_is_reported_not_created(tmp_path):
    missing = tmp_path / "gone.fencelens"
    with pytest.raises(ProjectFileError, match="no such project file"):
        read_sites(missing)
    with pytest.raises(ProjectFileError):
        load_site(SiteRequest(missing, "Demo", True), lambda *_: None)
    assert not missing.exists()


def test_load_site_derives_only_when_asked(project_path):
    stages = []
    request = SiteRequest(project_path, "Demo", True)
    got, view = load_site(request, lambda stage, _f: stages.append(stage))
    assert stages == ["derive", "load"] and got == request and view.site.name == "Demo"


def test_a_request_made_while_loading_replaces_the_result(session, project_path):
    loaded = []
    session.loaded.connect(lambda request, _view: loaded.append(request))
    first, second = (
        SiteRequest(project_path, "Demo", True),
        SiteRequest(project_path, "Demo", False),
    )
    session.load(first)
    session.load(second)
    wait_for_jobs(4)
    assert loaded == [second] and not session.is_busy


def test_tile_consent_is_per_site_and_project(session, tmp_path):
    a, b = tmp_path / "a.fencelens", tmp_path / "b.fencelens"
    session.allow_site(a, "North")
    assert session.is_site_allowed(a, "North")
    assert not session.is_site_allowed(a, "South") and not session.is_site_allowed(b, "North")
    stored = str(session.settings.value(site_session.SETTINGS_SITES_KEY))
    assert "North" not in stored and site_key(a, "North") in stored


def test_downloads_stop_when_the_background_is_switched_off(session, view, monkeypatch, tmp_path):
    monkeypatch.setattr(site_session, "tile_cache_dir", lambda: tmp_path / "tiles")
    calls = []
    monkeypatch.setattr(
        "fencelens.playback.tiles.fetch_bytes", lambda url: calls.append(url) or make_png()
    )
    tiles = [Tile(17, x, 1, (0.0, 1.0, 0.0, 1.0)) for x in range(3)]
    session.set_background(False)
    session.download_tiles(view, tiles)
    wait_for_jobs()
    assert calls == []
    batches = []
    session.tiles_ready.connect(batches.append)
    session.set_background(True)
    session.download_tiles(view, tiles)
    wait_for_jobs()
    assert len(calls) == 3 and batches[0].view is view and len(batches[0].tiles) == 3


def test_failed_tiles_are_counted_and_the_rest_delivered(session, view, monkeypatch, tmp_path):
    monkeypatch.setattr(site_session, "tile_cache_dir", lambda: tmp_path / "tiles")
    replies = iter([make_png(), b"<html>"])
    monkeypatch.setattr("fencelens.playback.tiles.fetch_bytes", lambda _url: next(replies))
    batches, failures = [], []
    session.tiles_ready.connect(batches.append)
    session.tiles_failed.connect(lambda *values: failures.append(values))
    session.set_background(True)
    session.download_tiles(view, [Tile(17, x, 1, (0.0, 1.0, 0.0, 1.0)) for x in range(2)])
    wait_for_jobs()
    assert len(batches[0].tiles) == 1
    assert failures[0][:2] == (1, 2) and "map tile" in failures[0][2]
