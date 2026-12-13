# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_window                                         ║
# ║  « nothing on screen without help »                              ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Text coverage, language switch, What's-this                     ║
# ║  links and the About dialog.                                     ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Main window: text coverage, language switch, What's-this links, About."""

from __future__ import annotations

from PySide6.QtCore import QTimer, QUrl
from PySide6.QtGui import QAction, QWhatsThisClickedEvent
from PySide6.QtWidgets import (
    QApplication,
    QDockWidget,
    QLineEdit,
    QMessageBox,
    QTextBrowser,
    QWidgetAction,
)

from fencelens import __version__
from fencelens.help_catalog import HelpLink
from fencelens.i18n import TextCatalog


class RecordingDesktop:
    """Stands in for QDesktopServices so no browser opens."""

    def __init__(self):
        self.urls = []

    def openUrl(self, url):  # noqa: N802
        self.urls.append(QUrl(url).toString())
        return True


def visible_actions(window):
    """Actions placed in a menu or toolbar, without separators, submenu entries and Qt's own.

    Qt's own: a toolbar's widget slots and a line edit's clear button.
    """
    return [
        action
        for action in window.findChildren(QAction)
        if action.associatedObjects()
        and not action.isSeparator()
        and action.menu() is None
        and not isinstance(action, QWidgetAction)
        and not isinstance(action.parent(), QLineEdit)
    ]


def test_every_visible_action_has_its_tip_and_a_help_link(window):
    actions = visible_actions(window)
    assert len(actions) >= 8
    for action in actions:
        assert action.statusTip(), action.text()
        assert action.toolTip() == action.statusTip(), action.text()
        assert 'href="help://' in action.whatsThis(), action.text()


def test_every_panel_has_a_tip_and_a_help_link(window):
    panels = [
        window.centralWidget(),
        *window.findChildren(QDockWidget),
        *window.findChildren(QTextBrowser),
    ]
    assert len(panels) >= 3
    for panel in panels:
        assert panel.toolTip(), panel
        assert 'href="help://' in panel.whatsThis(), panel


def test_language_switch_changes_menus_and_checks_the_language(window):
    window.set_texts(TextCatalog.load("de"))
    titles = [action.text() for action in window.menuBar().actions()]
    assert titles == ["&Datei", "&Ansicht", "&Einstellungen", "&Hilfe"]
    languages = window._menus["menu.settings.language"].actions()
    assert [action.data() for action in languages if action.isChecked()] == ["de"]
    assert window._actions["menu.view.timeline.cues"].text() == "&Signale"


def test_choosing_a_language_requests_it(window):
    requested = []
    window.language_requested.connect(requested.append)
    german = next(action for action in window.findChildren(QAction) if action.data() == "de")
    german.trigger()
    assert requested == ["de"]


def test_open_help_shows_the_panel_at_the_section(window):
    window.open_help("help://index#languages")
    assert not window.help_panel.isHidden()
    assert window.help_panel.current_link == HelpLink("index", "languages")
    assert "Languages" in window.help_panel.page_text()


def test_whats_this_help_link_opens_the_help_and_lets_the_bubble_close(window):
    handled = QApplication.sendEvent(window, QWhatsThisClickedEvent("help://index#keyboard"))
    assert window.help_panel.current_link == HelpLink("index", "keyboard")
    assert not handled


def test_whats_this_web_link_goes_to_the_desktop(window, monkeypatch):
    desktop = RecordingDesktop()
    monkeypatch.setattr("fencelens.gui.whats_this.QDesktopServices", desktop)
    QApplication.sendEvent(window, QWhatsThisClickedEvent("https://example.org"))
    assert desktop.urls == ["https://example.org"]
    assert window.help_panel.current_link is None


def test_about_shows_the_version_and_a_title_without_mnemonic(window):
    assert __version__ in window.about_text()
    for language in ("en", "de"):
        assert "&" not in TextCatalog.load(language).text("about.title")


def test_the_about_box_shows_the_logo(window, app_with_logo):
    seen = []

    def inspect_and_close():
        box = next(
            widget
            for widget in QApplication.topLevelWidgets()
            if isinstance(widget, QMessageBox) and widget.isVisible()
        )
        seen.append(box.iconPixmap().toImage())
        box.accept()

    QTimer.singleShot(0, inspect_and_close)
    window._show_about()
    # macOS shows the About box without blocking: the call returns before the timer.
    QApplication.processEvents()
    size = seen[0].size()
    logo = window.windowIcon().pixmap(size).toImage()
    assert not logo.isNull() and seen[0] == logo.convertToFormat(seen[0].format())


def test_a_closed_window_answers_no_more_links(window, monkeypatch):
    desktop = RecordingDesktop()
    monkeypatch.setattr("fencelens.gui.whats_this.QDesktopServices", desktop)
    window.close()
    QApplication.sendEvent(window, QWhatsThisClickedEvent("https://example.org"))
    assert desktop.urls == []
