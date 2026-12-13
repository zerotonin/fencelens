# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_start_panel                                    ║
# ║  « one click from an empty window »                              ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Import, open, demo and getting started                          ║
# ║  from a window without a project.                                ║
# ╚══════════════════════════════════════════════════════════════════╝
"""A window without a project: one click to import, open, the demo or the guide."""

from __future__ import annotations

from PySide6.QtWidgets import QFileDialog

from fencelens.gui import window as window_module
from fencelens.gui.start_panel import (
    START_ACTIONS,
    START_COLUMN_WIDTH_PX,
    START_DESCRIPTION_MAX_CHARS,
    StartPanel,
)
from fencelens.i18n import TextCatalog


def test_an_empty_window_shows_the_start_panel_with_every_button(window):
    panel = window.centralWidget().currentWidget()
    assert isinstance(panel, StartPanel)
    assert list(panel.buttons) == list(START_ACTIONS)
    assert panel.buttons["import"].text() == "Import data…"
    assert all(button.text() and button.description() for button in panel.buttons.values())


def test_import_opens_the_wizard(window, monkeypatch):
    opened = []

    class FakeWizard:
        def __init__(self, _texts, project, _parent):
            opened.append(project)

        def exec(self) -> int:
            return 0

    monkeypatch.setattr(window_module, "ImportWizard", FakeWizard)
    window._welcome.buttons["import"].click()
    assert opened == [None]


def test_open_asks_for_a_project_file(window, monkeypatch):
    asked = []

    def choose(*_args, **_kwargs):
        asked.append(True)
        return "", ""

    monkeypatch.setattr(QFileDialog, "getOpenFileName", choose)
    window._welcome.buttons["open"].click()
    assert asked


def test_demo_and_guide_open_the_demo_and_getting_started(window):
    built = []

    class FakeOpener:
        def open(self, texts: TextCatalog) -> None:
            built.append(texts.language)

    window._demo = FakeOpener()
    window._welcome.buttons["demo"].click()
    assert built == ["en"]
    window._welcome.buttons["guide"].click()
    assert window.help_panel.isVisibleTo(window)
    assert window.help_panel.current_link.page == "getting_started"


def test_the_buttons_follow_the_language(window):
    window.set_texts(TextCatalog.load("de"))
    assert window._welcome.buttons["import"].text() == "Daten importieren…"
    assert "Strg+I" in window._welcome.buttons["import"].whatsThis()


def test_every_description_fits_on_its_button():
    for language in ("en", "de"):
        texts = TextCatalog.load(language)
        for key in START_ACTIONS:
            tip = texts.text(f"welcome.{key}.tip")
            assert len(tip) <= START_DESCRIPTION_MAX_CHARS, (language, key, tip)


def test_the_column_shrinks_with_a_narrow_window(qapp):
    panel = StartPanel({key: lambda: None for key in START_ACTIONS})
    panel.resize(1200, 600)
    panel.show()
    qapp.processEvents()
    wide = panel.buttons["import"].width()
    panel.resize(400, 600)
    qapp.processEvents()
    narrow = panel.buttons["import"].width()
    panel.close()
    assert wide <= START_COLUMN_WIDTH_PX and narrow < 400 < wide
