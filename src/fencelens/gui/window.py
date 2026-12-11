# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — gui.window                                          ║
# ║  « menus, language and help »                                    ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  File, Settings and Help menus; What's-this                      ║
# ║  links open the help panel.                                      ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Main window: menus, the language switch and the help panel."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QEvent, QObject, Qt, QUrl, Signal
from PySide6.QtGui import QAction, QActionGroup, QDesktopServices, QKeySequence
from PySide6.QtWidgets import QApplication, QLabel, QMainWindow, QMenu, QMessageBox, QWhatsThis

from fencelens import __version__
from fencelens.constants import HELP_HOME_URL, HELP_SCHEME, LANGUAGES
from fencelens.gui.help_panel import HelpPanel
from fencelens.gui.texts import apply_texts, apply_tips
from fencelens.help_catalog import HelpCatalog
from fencelens.i18n import TextCatalog

WELCOME_KEY = "welcome"


class MainWindow(QMainWindow):
    """Top-level window; asks for a language switch through ``language_requested``."""

    language_requested = Signal(str)

    def __init__(self, texts: TextCatalog, help_catalog: HelpCatalog) -> None:
        super().__init__()
        self._texts = texts
        self._menus: dict[str, QMenu] = {}
        self._actions: dict[str, QAction] = {}
        self._welcome = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        self.setCentralWidget(self._welcome)
        self.statusBar()
        self.help_panel = HelpPanel(help_catalog, texts)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.help_panel)
        self.help_panel.hide()
        self._build_file_menu()
        self._build_settings_menu()
        self._build_help_menu()
        self._retranslate()
        # What's-this bubbles report link clicks to whichever widget they belong to.
        QApplication.instance().installEventFilter(self)

    def set_texts(self, texts: TextCatalog) -> None:
        """Show every text of the window and the help panel in a new language."""
        self._texts = texts
        self.help_panel.set_texts(texts)
        self._retranslate()

    def open_help(self, url: str = HELP_HOME_URL) -> None:
        """Show the help panel first: it can only scroll to a section once laid out."""
        self.help_panel.show()
        self.help_panel.raise_()
        self.help_panel.show_link(url)

    def about_text(self) -> str:
        return self._texts.text("about.text", version=__version__)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # noqa: N802
        """Follow a link clicked inside a What's-this bubble.

        Returns False so the event stays unhandled, which makes Qt close the bubble.
        """
        if event.type() == QEvent.Type.WhatsThisClicked:
            href = event.href()
            if href.startswith(f"{HELP_SCHEME}://"):
                self.open_help(href)
            else:
                QDesktopServices.openUrl(QUrl(href))
            return False
        return super().eventFilter(watched, event)

    def _retranslate(self) -> None:
        self.setWindowTitle(self._texts.text("app.title"))
        self._welcome.setText(self._texts.text(f"{WELCOME_KEY}.label"))
        apply_tips(self._welcome, self._texts, WELCOME_KEY)
        for key, menu in self._menus.items():
            menu.setTitle(self._texts.text(f"{key}.title"))
        for key, action in self._actions.items():
            apply_texts(action, self._texts, key)
        self._actions[f"menu.settings.language.{self._texts.language}"].setChecked(True)

    def _build_file_menu(self) -> None:
        menu = self._add_menu("menu.file", self.menuBar())
        quit_action = self._add_action(menu, "menu.file.quit", self.close)
        # StandardKey.Quit is empty on Windows; Qt maps Ctrl to Cmd on macOS.
        quit_action.setShortcut(QKeySequence("Ctrl+Q"))

    def _build_settings_menu(self) -> None:
        settings = self._add_menu("menu.settings", self.menuBar())
        languages = self._add_menu("menu.settings.language", settings)
        group = QActionGroup(self)
        for code in LANGUAGES:
            action = self._add_action(languages, f"menu.settings.language.{code}", None)
            action.setCheckable(True)
            action.setData(code)
            group.addAction(action)
        group.triggered.connect(lambda action: self.language_requested.emit(action.data()))

    def _build_help_menu(self) -> None:
        menu = self._add_menu("menu.help", self.menuBar())
        contents = self._add_action(menu, "menu.help.contents", self.open_help)
        contents.setShortcut(QKeySequence(QKeySequence.StandardKey.HelpContents))
        whats_this = self._add_action(menu, "menu.help.whats_this", QWhatsThis.enterWhatsThisMode)
        whats_this.setShortcut(QKeySequence("Shift+F1"))
        self._add_action(menu, "menu.help.about", self._show_about)

    def _add_menu(self, key: str, parent: QMenu | QObject) -> QMenu:
        menu = parent.addMenu("")
        menu.setToolTipsVisible(True)
        self._menus[key] = menu
        return menu

    def _add_action(self, menu: QMenu, key: str, slot: Callable[[], object] | None) -> QAction:
        action = menu.addAction("")
        if slot is not None:
            action.triggered.connect(lambda _checked=False: slot())
        self._actions[key] = action
        return action

    def _show_about(self) -> None:
        QMessageBox.about(self, self._texts.text("about.title"), self.about_text())
