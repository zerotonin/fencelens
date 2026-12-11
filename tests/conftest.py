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


@pytest.fixture
def window(qapp):
    from fencelens.gui.window import MainWindow
    from fencelens.help_catalog import HelpCatalog
    from fencelens.i18n import TextCatalog

    main_window = MainWindow(TextCatalog.load("en"), HelpCatalog())
    main_window.resize(900, 600)
    yield main_window
    qapp.removeEventFilter(main_window)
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
