# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — conftest                                            ║
# ║  « Qt without a screen »                                         ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Offscreen QApplication, temporary help trees                    ║
# ║  and a main window per test.                                     ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Shared fixtures; Qt runs without a display."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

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
