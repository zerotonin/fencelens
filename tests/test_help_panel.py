# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_help_panel                                     ║
# ║  « back, forward, and the right section »                        ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Navigation, links, language switch and                          ║
# ║  scrolling to sections.                                          ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Help panel: navigation, links, language switch and scrolling to sections."""

from __future__ import annotations

import pytest
from PySide6.QtCore import QUrl
from PySide6.QtWidgets import QApplication

from fencelens.gui.help_browser import find_images
from fencelens.gui.help_panel import HelpPanel
from fencelens.help_catalog import HelpCatalog, HelpLink
from fencelens.i18n import TextCatalog

FILLER = "\n\n".join(f"Paragraph {i} of filler text." for i in range(80))
LONG_PAGE = (
    f"# Start\n\n{FILLER}\n\n## *Styled* heading {{#styled}}\n\n{FILLER}\n\n"
    f"## Twin {{#first}}\n\n{FILLER}\n\n## Twin {{#second}}\n\n{FILLER}\n"
)


class RecordingDesktop:
    """Stands in for QDesktopServices so no browser opens."""

    def __init__(self):
        self.urls = []

    def openUrl(self, url):  # noqa: N802
        self.urls.append(url.toString())
        return True


@pytest.fixture
def panel(qapp):
    help_panel = HelpPanel(HelpCatalog(), TextCatalog.load("en"))
    help_panel.resize(400, 300)
    help_panel.show()
    yield help_panel
    help_panel.close()
    help_panel.deleteLater()


@pytest.fixture
def long_panel(qapp, make_help_catalog):
    catalog = make_help_catalog({"en": {"index": LONG_PAGE}})
    help_panel = HelpPanel(catalog, TextCatalog.load("en"))
    help_panel.resize(400, 300)
    help_panel.show()
    yield help_panel
    help_panel.close()
    help_panel.deleteLater()


def test_back_forward_and_home(panel):
    panel.show_link("help://index#keyboard")
    panel.show_link("help://index#languages")
    panel.go_back()
    assert panel.current_link == HelpLink("index", "keyboard")
    panel.go_forward()
    assert panel.current_link == HelpLink("index", "languages")
    panel.go_home()
    assert panel.current_link == HelpLink("index")


def test_follows_the_language_switch(panel):
    panel.show_link("help://index#languages")
    panel.set_texts(TextCatalog.load("de"))
    assert "Sprachen" in panel.page_text()
    assert panel.windowTitle() == "Hilfe"


def test_missing_page_shows_a_message(panel):
    panel.show_link("help://nowhere")
    assert "help://nowhere" in panel.page_text()


def test_malformed_link_shows_a_message_instead_of_failing(panel):
    panel.show_link("help://vendors/Monil.x")
    assert "help://vendors/Monil.x" in panel.page_text()
    assert panel.current_link is None


def test_missing_section_still_shows_the_page(panel):
    panel.show_link("help://index#nowhere")
    assert "Languages" in panel.page_text()


def test_scrolls_to_a_heading_with_markup(long_panel):
    long_panel.show_link("help://index#styled")
    assert long_panel.scroll_position() > 0


def test_scrolls_to_the_right_one_of_two_equal_headings(long_panel):
    long_panel.show_link("help://index#first")
    first = long_panel.scroll_position()
    long_panel.show_link("help://index#second")
    assert long_panel.scroll_position() > first > 0


def test_same_page_link_scrolls_without_leaving_the_page(long_panel):
    long_panel.show_link("help://index")
    long_panel._browser.anchorClicked.emit(QUrl("#second"))
    assert long_panel.current_link == HelpLink("index", "second")
    assert long_panel.scroll_position() > 0


def test_help_link_in_the_page_is_followed(panel):
    panel.show_link("help://index")
    panel._browser.anchorClicked.emit(QUrl("help://index#keyboard"))
    assert panel.current_link == HelpLink("index", "keyboard")


def test_relative_page_link_is_taken_from_the_help_root(panel):
    panel.show_link("help://index")
    panel._browser.anchorClicked.emit(QUrl("index.md#languages"))
    assert panel.current_link == HelpLink("index", "languages")


def test_web_link_goes_to_the_desktop(panel, monkeypatch):
    desktop = RecordingDesktop()
    monkeypatch.setattr("fencelens.gui.help_panel.QDesktopServices", desktop)
    panel._browser.anchorClicked.emit(QUrl("https://example.org"))
    assert desktop.urls == ["https://example.org"]


def test_searching_lists_sections_and_back_returns_to_the_page(panel):
    panel.show_link("help://dashboard")
    panel._search.setText("success ratio")
    panel._search.returnPressed.emit()
    assert panel.page_text().startswith("Search results for “success ratio”")
    assert "Glossary › Success ratio" in panel.page_text()
    panel.go_back()
    assert panel.current_link == HelpLink("dashboard") and "Search results" not in panel.page_text()


def test_a_search_without_hits_says_so_in_the_language(qapp):
    help_panel = HelpPanel(HelpCatalog(), TextCatalog.load("de"))
    help_panel.search("zzzqqq")
    assert "Nichts gefunden für „zzzqqq“" in help_panel.page_text()
    help_panel.deleteLater()


def test_a_picture_is_shown_no_wider_than_the_panel(panel):
    panel.show_link("help://getting_started#demo")
    images = find_images(panel._browser.document())
    assert len(images) == 1
    _, _, image = images[0]
    assert 0 < image.width() <= panel._browser.viewport().width()
    assert image.height() < image.width()
    panel.resize(800, 300)
    QApplication.processEvents()
    _, _, wider = find_images(panel._browser.document())[0]
    assert wider.width() > image.width()


def test_an_empty_or_one_letter_query_changes_nothing(panel):
    panel.show_link("help://dashboard")
    shown = panel.page_text()
    for query in ("", "   ", "a.b"):
        panel.search(query)
        assert panel.page_text() == shown


def test_markup_in_the_query_is_shown_not_obeyed(panel):
    panel.search("<b>THI</b> [demo](fencelens:open-demo)")
    assert 'href="fencelens:' not in panel._browser.toHtml()
    assert "<b>THI</b> [demo](fencelens:open-demo)" in panel.page_text()


def test_results_follow_a_language_switch(panel):
    panel.search("Hp30")
    panel.set_texts(TextCatalog.load("de"))
    assert panel.page_text().startswith("Suchergebnisse für „Hp30“")
    panel.set_texts(TextCatalog.load("en"))
