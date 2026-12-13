# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_whats_this                                     ║
# ║  « help to the panel, the web to the browser »                   ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Links in What's-this bubbles, and none                          ║
# ║  after the window stopped listening.                             ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Links in What's-this bubbles: help links to the panel, others to the browser."""

from __future__ import annotations

from PySide6.QtCore import QObject, QUrl
from PySide6.QtGui import QWhatsThisClickedEvent
from PySide6.QtWidgets import QApplication

from fencelens.gui import whats_this
from fencelens.gui.whats_this import WhatsThisLinks


class RecordingDesktop:
    """Stands in for QDesktopServices so no browser opens."""

    def __init__(self):
        self.urls = []

    def openUrl(self, url):  # noqa: N802
        self.urls.append(QUrl(url).toString())
        return True


def test_help_links_go_to_the_help_and_others_to_the_browser(qapp, monkeypatch):
    desktop, opened = RecordingDesktop(), []
    monkeypatch.setattr(whats_this, "QDesktopServices", desktop)
    owner = QObject()
    links = WhatsThisLinks(opened.append, owner)
    try:
        QApplication.sendEvent(owner, QWhatsThisClickedEvent("help://glossary#thi"))
        QApplication.sendEvent(owner, QWhatsThisClickedEvent("https://example.org"))
    finally:
        links.stop()
    assert opened == ["help://glossary#thi"] and desktop.urls == ["https://example.org"]


def test_after_stop_no_link_is_followed(qapp, monkeypatch):
    opened = []
    owner = QObject()
    WhatsThisLinks(opened.append, owner).stop()
    QApplication.sendEvent(owner, QWhatsThisClickedEvent("help://glossary#thi"))
    assert opened == []
