# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — conftest                                            ║
# ║  « Qt without a screen »                                         ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Offscreen QApplication, temporary help trees,                   ║
# ║  a main window per test and a project                            ║
# ║  with one imported site.                                         ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Shared fixtures: Qt without a display, and a project with one imported site."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from bundles import build_bundle
from fencelens.importers.cleanup import clean_bundle
from fencelens.model.project import ImportResult, ProjectFile
from fencelens.model.report import ImportReport
from fencelens.model.site import SiteInfo

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

VENDOR_FIXTURES = Path(__file__).parent / "fixtures" / "vendors"


def vendor_files(vendor: str) -> list[Path]:
    """The fixture files of one vendor."""
    return sorted((VENDOR_FIXTURES / vendor).glob("*.csv"))


@pytest.fixture
def fake_importer(monkeypatch):
    """Register only :class:`bundles.FakeImporter`, for vendor-neutral pipeline tests."""
    from bundles import FakeImporter

    monkeypatch.setattr("fencelens.importers.IMPORTERS", (FakeImporter(),))


@pytest.fixture(scope="session")
def qapp():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


@pytest.fixture
def app_with_logo(qapp):
    """The shared app set up as ``main()`` does it; restored afterwards."""
    from fencelens.gui.app import configure_app

    before = (
        qapp.applicationName(),
        qapp.organizationName(),
        qapp.desktopFileName(),
        qapp.windowIcon(),
    )
    configure_app(qapp)
    yield qapp
    qapp.setApplicationName(before[0])
    qapp.setOrganizationName(before[1])
    qapp.setDesktopFileName(before[2])
    qapp.setWindowIcon(before[3])


@pytest.fixture
def make_help_catalog(tmp_path):
    """Write ``{language: {page: markdown}}`` below a temporary folder and open it."""
    from fencelens.help_catalog import HelpCatalog

    def make(pages):
        for language, files in pages.items():
            for name, text in files.items():
                path = tmp_path / "help" / language / f"{name}.md"
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding="utf-8")
        return HelpCatalog(tmp_path / "help")

    return make


@pytest.fixture(autouse=True)
def no_tile_server(monkeypatch):
    """No test reaches the real tile server; tests that need tiles bring a fake one."""
    from fencelens.errors import FetchError

    def refuse(_url):
        raise FetchError("no tile server in tests")

    monkeypatch.setattr("fencelens.playback.tiles.fetch_bytes", refuse)


@pytest.fixture
def window(qapp, tmp_path):
    """The main window with its settings in a temporary file, never the user's.

    The map background starts off, so tests without tiles download nothing.
    """
    from PySide6.QtCore import QSettings

    from fencelens.gui.site_session import store_background
    from fencelens.gui.window import MainWindow
    from fencelens.help_catalog import HelpCatalog
    from fencelens.i18n import TextCatalog

    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    store_background(settings, False)
    main_window = MainWindow(TextCatalog.load("en"), HelpCatalog(), settings)
    main_window.resize(900, 600)
    yield main_window
    main_window._links.stop()
    main_window.close()
    main_window.deleteLater()


@pytest.fixture
def imported():
    """The synthetic neutral bundle, cleaned, as site 'Demo'."""
    cleaned = clean_bundle(build_bundle())
    report = ImportReport("fake", "2026-06-01T10:00:00.000+00:00", {"fixes": 7}, cleaned.findings)
    return ImportResult(SiteInfo("Demo", "Europe/Berlin", cleaned.centre), cleaned.bundle, report)


@pytest.fixture
def project_path(tmp_path, imported):
    """A project file holding the site 'Demo'."""
    path = tmp_path / "study.fencelens"
    with ProjectFile.open(path) as project:
        project.add_site(imported)
    return path


@pytest.fixture(scope="session")
def view():
    """The synthetic fence site with weather, ready for playback."""
    from playback_data import build_view

    return build_view(with_weather=True)


@pytest.fixture
def dashboard(qapp, view):
    """A dashboard on ``view`` in English."""
    from fencelens.gui.dashboard.dashboard import Dashboard
    from fencelens.i18n import TextCatalog

    board = Dashboard(view, TextCatalog.load("en"))
    board.resize(1200, 800)
    yield board
    board.stop()
    board.deleteLater()


@pytest.fixture(autouse=True)
def no_message_boxes(monkeypatch):
    """A message box no test asked for fails the test instead of blocking it.

    Offscreen nobody can close a modal box, so a test that hits one would
    hang. Tests that expect boxes use ``answers``, which replaces this.
    """
    from PySide6.QtWidgets import QMessageBox

    shown = []
    for name in ("question", "warning", "critical", "information"):
        monkeypatch.setattr(QMessageBox, name, lambda *args, _n=name: shown.append((_n, args[-1])))
    yield
    assert not shown, f"unexpected message boxes: {shown}"


@pytest.fixture
def answers(monkeypatch):
    """Scripted message boxes: ``replies`` answer questions in turn (Yes when empty);
    asked questions and shown warnings are recorded."""
    from types import SimpleNamespace

    from PySide6.QtWidgets import QMessageBox

    record = SimpleNamespace(replies=[], questions=[], warnings=[])

    def ask(_parent, _title, text):
        record.questions.append(text)
        yes = record.replies.pop(0) if record.replies else True
        return QMessageBox.StandardButton.Yes if yes else QMessageBox.StandardButton.No

    monkeypatch.setattr(QMessageBox, "question", ask)
    monkeypatch.setattr(QMessageBox, "warning", lambda _p, _t, text: record.warnings.append(text))
    return record


LOGGER = (
    "t,temp,rh\n"
    "2026-06-01T08:00:00Z,15,80\n"
    "2026-06-01T08:10:00Z,16,79\n"
    "2026-06-01T08:20:00Z,99,78\n"
)


@pytest.fixture
def offline(monkeypatch):
    """Any attempt to go online fails the test."""

    def refuse(*_args, **_kwargs):
        raise AssertionError("tried to go online")

    monkeypatch.setattr("urllib.request.OpenerDirector.open", refuse)


@pytest.fixture
def logger(tmp_path):
    data = tmp_path / "w.csv"
    data.write_text(LOGGER, encoding="utf-8")
    preset = tmp_path / "logger.json"
    preset.write_text(
        json.dumps({"columns": {"time": "t", "air_temp": "temp", "rel_humidity": "rh"}}),
        encoding="utf-8",
    )
    return preset, data
