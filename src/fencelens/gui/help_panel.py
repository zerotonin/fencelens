# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — gui.help_panel                                      ║
# ║  « clickable help beside the work »                              ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Dockable Markdown browser with back, forward                    ║
# ║  and home; follows the language switch.                          ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Dockable help browser: Markdown pages, clickable links, back and forward."""

from __future__ import annotations

from PySide6.QtCore import QUrl
from PySide6.QtGui import (
    QAction,
    QDesktopServices,
    QTextBlock,
    QTextCharFormat,
    QTextCursor,
)
from PySide6.QtWidgets import QDockWidget, QTextBrowser, QToolBar, QVBoxLayout, QWidget

from fencelens.constants import HELP_HOME_URL, HELP_SCHEME
from fencelens.gui.texts import apply_texts, apply_tips
from fencelens.help_catalog import HelpCatalog, HelpLink, LinkHistory, parse_help_url
from fencelens.i18n import TextCatalog

PANEL_KEY = "help_panel"


class HelpPanel(QDockWidget):
    """Help pages in the active language, opened from links or the Help menu."""

    def __init__(self, help_catalog: HelpCatalog, texts: TextCatalog) -> None:
        super().__init__()
        self.setObjectName(PANEL_KEY)
        self._help_catalog = help_catalog
        self._texts = texts
        self._history = LinkHistory()
        self._browser = QTextBrowser()
        self._browser.setOpenLinks(False)
        self._browser.anchorClicked.connect(self._on_anchor_clicked)
        self._actions = self._build_toolbar_actions()
        self.setWidget(self._build_body())
        self.set_texts(texts)

    @property
    def current_link(self) -> HelpLink | None:
        return self._history.current

    def page_text(self) -> str:
        return self._browser.toPlainText()

    def scroll_position(self) -> int:
        return self._browser.verticalScrollBar().value()

    def set_texts(self, texts: TextCatalog) -> None:
        """Switch language and redisplay the current page in it."""
        self._texts = texts
        self.setWindowTitle(texts.text(f"{PANEL_KEY}.label"))
        apply_tips(self, texts, PANEL_KEY)
        apply_tips(self._browser, texts, PANEL_KEY)
        for key, action in self._actions.items():
            apply_texts(action, texts, key)
        if self._history.current is not None:
            self._render(self._history.current)

    def show_link(self, url: str) -> None:
        """Open a ``help://page#section`` link and add it to the history."""
        try:
            link = parse_help_url(url)
        except ValueError:
            self._browser.setPlainText(self._texts.text("help.page_missing", page=url))
            return
        self._history.visit(link)
        self._render(link)

    def go_back(self) -> None:
        if self._history.can_go_back:
            self._render(self._history.back())

    def go_forward(self) -> None:
        if self._history.can_go_forward:
            self._render(self._history.forward())

    def go_home(self) -> None:
        self.show_link(HELP_HOME_URL)

    def _build_toolbar_actions(self) -> dict[str, QAction]:
        slots = {
            f"{PANEL_KEY}.back": self.go_back,
            f"{PANEL_KEY}.forward": self.go_forward,
            f"{PANEL_KEY}.home": self.go_home,
        }
        actions = {}
        for key, slot in slots.items():
            action = QAction(self)
            action.triggered.connect(slot)
            actions[key] = action
        return actions

    def _build_body(self) -> QWidget:
        toolbar = QToolBar()
        toolbar.addActions(list(self._actions.values()))
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(toolbar)
        layout.addWidget(self._browser)
        return body

    def _render(self, link: HelpLink) -> None:
        """Show the page of ``link``; an unknown section just shows the page from the top."""
        try:
            page = self._help_catalog.load_page(self._texts.language, link.page)
        except FileNotFoundError:
            self._browser.setPlainText(self._texts.text("help.page_missing", page=link.to_url()))
        else:
            self._browser.setMarkdown(page.markdown)
            self._name_headings(page.anchors)
            if link.section in page.anchors:
                self._browser.scrollToAnchor(link.section)
        self._actions[f"{PANEL_KEY}.back"].setEnabled(self._history.can_go_back)
        self._actions[f"{PANEL_KEY}.forward"].setEnabled(self._history.can_go_forward)

    def _name_headings(self, anchors: dict[str, int]) -> None:
        """Attach each anchor id to its rendered heading, so ``scrollToAnchor`` finds it."""
        anchor_by_heading = {position: anchor for anchor, position in anchors.items()}
        block = self._browser.document().begin()
        position = 0
        while block.isValid():
            if block.blockFormat().headingLevel() > 0:
                if position in anchor_by_heading:
                    name_block(block, anchor_by_heading[position])
                position += 1
            block = block.next()

    def _on_anchor_clicked(self, url: QUrl) -> None:
        if url.scheme() == HELP_SCHEME:
            self.show_link(url.toString())
        elif not url.scheme():
            self.show_link(self._to_help_url(url))
        else:
            QDesktopServices.openUrl(url)

    def _to_help_url(self, url: QUrl) -> str:
        """Turn ``#section`` or ``page.md#section`` into a help link.

        Relative pages are taken from the help root, whatever page links to them.
        """
        current = self._history.current
        page = url.path().removesuffix(".md") or (current.page if current else "")
        section = f"#{url.fragment()}" if url.hasFragment() else ""
        return f"{HELP_SCHEME}://{page}{section}"


def name_block(block: QTextBlock, anchor: str) -> None:
    """Give the text of ``block`` the anchor name ``anchor``."""
    cursor = QTextCursor(block)
    cursor.movePosition(QTextCursor.MoveOperation.EndOfBlock, QTextCursor.MoveMode.KeepAnchor)
    char_format = QTextCharFormat()
    char_format.setAnchor(True)
    char_format.setAnchorNames([anchor])
    cursor.mergeCharFormat(char_format)
