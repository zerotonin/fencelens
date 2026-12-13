# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — gui.window                                          ║
# ║  « menus, sites, dashboard and help »                            ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  File, View, Settings and Help menus, the site                   ║
# ║  picker and the dashboard; What's-this links                     ║
# ║  open the help panel.                                            ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Main window: menus, the site picker, the dashboard and the help panel."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QEvent, QObject, QSettings, Qt, QUrl, Signal
from PySide6.QtGui import QAction, QActionGroup, QCloseEvent, QDesktopServices, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QStackedWidget,
    QToolBar,
    QWhatsThis,
)

from fencelens import __version__
from fencelens.constants import (
    GETTING_STARTED_URL,
    HELP_HOME_URL,
    HELP_SCHEME,
    LANGUAGES,
    OPEN_DEMO_ACTION,
    PROJECT_SUFFIX,
    SETTINGS_WELCOMED_KEY,
    TILE_HOST,
)
from fencelens.errors import FencelensError
from fencelens.gui.dashboard.dashboard import Dashboard
from fencelens.gui.dashboard.export import export_stem, export_view
from fencelens.gui.dashboard.timeline import ROWS
from fencelens.gui.demo_opener import DemoOpener
from fencelens.gui.help_panel import HelpPanel
from fencelens.gui.import_wizard import ImportWizard
from fencelens.gui.site_session import (
    SiteRequest,
    SiteSession,
    TileBatch,
    plan_tiles,
    read_sites,
)
from fencelens.gui.texts import apply_texts, apply_tips
from fencelens.help_catalog import HelpCatalog
from fencelens.i18n import TextCatalog
from fencelens.playback.view import SiteView

WELCOME_KEY = "welcome"
SITE_PICKER_KEY = "site_picker"
TIMELINE_MENU_KEY = "menu.view.timeline"
SETTINGS_HIDDEN_ROWS_KEY = "timeline/hidden"


class MainWindow(QMainWindow):
    """Top-level window; asks for a language switch through ``language_requested``."""

    language_requested = Signal(str)

    def __init__(
        self, texts: TextCatalog, help_catalog: HelpCatalog, settings: QSettings | None = None
    ) -> None:
        super().__init__()
        self._texts = texts
        self._menus: dict[str, QMenu] = {}
        self._actions: dict[str, QAction] = {}
        self.project_path: Path | None = None
        self.dashboard: Dashboard | None = None
        self.session = SiteSession(settings or QSettings(), self)
        self._connect_session()
        self._welcome = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        self._stack = QStackedWidget()
        self._stack.addWidget(self._welcome)
        self.setCentralWidget(self._stack)
        self.statusBar()
        self.help_panel = HelpPanel(help_catalog, texts)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.help_panel)
        self.help_panel.hide()
        # What a ``fencelens:<name>`` link in the help does.
        self.help_actions: dict[str, Callable[[], None]] = {OPEN_DEMO_ACTION: self.open_demo}
        self._demo = DemoOpener(self)
        self.help_panel.action_requested.connect(self._on_help_action)
        self._build_site_picker()
        self._build_file_menu()
        self._build_view_menu()
        self._build_settings_menu()
        self._build_help_menu()
        self._retranslate()
        # What's-this bubbles report link clicks to whichever widget they belong to.
        QApplication.instance().installEventFilter(self)

    def set_texts(self, texts: TextCatalog) -> None:
        """Show every text of the window and the help panel in a new language."""
        self._texts = texts
        self.help_panel.set_texts(texts)
        if self.dashboard is not None:
            self.dashboard.set_texts(texts)
        self._retranslate()

    def open_help(self, url: str = HELP_HOME_URL) -> None:
        """Show the help panel first: it can only scroll to a section once laid out."""
        self.help_panel.show()
        self.help_panel.raise_()
        self.help_panel.show_link(url)

    def welcome_once(self) -> None:
        """On the very first start, open the help on *Getting started*."""
        settings = self.session.settings
        if not settings.value(SETTINGS_WELCOMED_KEY, False, type=bool):
            self.open_help(GETTING_STARTED_URL)
            settings.setValue(SETTINGS_WELCOMED_KEY, True)

    def open_demo(self) -> None:
        """Open the demo project, building it in the user's data folder the first time."""
        self._demo.open(self._texts)

    def about_text(self) -> str:
        return self._texts.text("about.text", version=__version__)

    def open_project(self, path: Path, site: str | None = None) -> None:
        """List the sites of the project at ``path`` and load ``site`` (or the first)."""
        try:
            sites = read_sites(path)
        except FencelensError as error:
            self._warn(str(error))
            return
        self.project_path = path
        self._derived = sites
        self.site_box.blockSignals(True)
        self.site_box.clear()
        self.site_box.addItems(list(sites))
        if site in sites:
            self.site_box.setCurrentText(site)
        self.site_box.blockSignals(False)
        self.site_bar.setVisible(bool(sites))
        if sites:
            self.load_site(self.site_box.currentText())

    def load_site(self, name: str) -> None:
        """Load site ``name`` of the open project; asks before deriving its measures."""
        if self.project_path is None:
            return
        derive = not self._derived.get(name, False)
        if derive and not self._ask("dashboard.ask_derive", site=name):
            self._show_current_site_in_picker()
            return
        self.statusBar().showMessage(self._texts.text("status.loading", site=name))
        self.session.load(SiteRequest(self.project_path, name, derive))

    def show_site(self, request: SiteRequest, view: SiteView) -> None:
        """Replace the dashboard with one for ``view``, unless the user moved on meanwhile."""
        if request.project != self.project_path:
            return
        self._derived[view.site.name] = True
        if request.site != self.site_box.currentText():
            return
        self.statusBar().clearMessage()
        if self.dashboard is not None:
            self.dashboard.stop()
            self._stack.removeWidget(self.dashboard)
            self.dashboard.deleteLater()
        self.dashboard = Dashboard(view, self._texts, self._hidden_rows())
        available = {row.key for row in self.dashboard.timeline.available}
        for key, action in self._row_actions().items():
            action.setEnabled(key in available)
        self._stack.addWidget(self.dashboard)
        self._stack.setCurrentWidget(self.dashboard)
        self._actions["menu.file.export"].setEnabled(True)
        self._show_tiles()

    def _show_current_site_in_picker(self) -> None:
        if self.dashboard is not None:
            self.site_box.blockSignals(True)
            self.site_box.setCurrentText(self.dashboard.view.site.name)
            self.site_box.blockSignals(False)

    def _show_tiles(self) -> None:
        """Draw cached tiles and download the missing ones, saying where from."""
        board = self.dashboard
        if board is None or not self.session.is_background_on or self.project_path is None:
            return
        cached, missing = plan_tiles(board.view, board.map.extent)
        board.map.add_tiles(cached)
        if not missing:
            return
        values = {"count": len(missing), "host": TILE_HOST}
        self.statusBar().showMessage(self._texts.text("status.tiles_loading", **values))
        self.session.download_tiles(board.view, missing)

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        """Stop watching the application's events; a closed window answers no links."""
        QApplication.instance().removeEventFilter(self)
        super().closeEvent(event)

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

    def _connect_session(self) -> None:
        self.session.loaded.connect(self.show_site)
        self.session.failed.connect(self._on_failed)
        self.session.tiles_failed.connect(self._on_tiles_failed)
        self.session.progress.connect(
            lambda stage, _fraction: self.statusBar().showMessage(
                self._texts.text(f"status.{stage}")
            )
        )
        self.session.tiles_ready.connect(self._on_tiles_ready)

    def _on_tiles_ready(self, batch: TileBatch) -> None:
        """Draw tiles only on the view they were fetched for: their metres are its metres."""
        if self.dashboard is not None and self.dashboard.view is batch.view:
            self.dashboard.map.add_tiles(batch.tiles)
            values = {"count": len(batch.tiles), "host": TILE_HOST}
            self.statusBar().showMessage(self._texts.text("status.tiles_loaded", **values))

    def _on_tiles_failed(self, n_failed: int, n_total: int, reason: str) -> None:
        values = {"failed": n_failed, "total": n_total, "reason": reason}
        self.statusBar().showMessage(self._texts.text("status.tiles_failed", **values))

    def _on_failed(self, message: str) -> None:
        self.statusBar().clearMessage()
        self._show_current_site_in_picker()
        self._warn(message)

    def _retranslate(self) -> None:
        self.setWindowTitle(self._texts.text("app.title"))
        self._welcome.setText(self._texts.text(f"{WELCOME_KEY}.label"))
        apply_tips(self._welcome, self._texts, WELCOME_KEY)
        apply_tips(self._stack, self._texts, WELCOME_KEY)
        self.site_label.setText(self._texts.text(f"{SITE_PICKER_KEY}.label"))
        apply_tips(self.site_box, self._texts, SITE_PICKER_KEY)
        for key, menu in self._menus.items():
            menu.setTitle(self._texts.text(f"{key}.title"))
        for key, action in self._actions.items():
            apply_texts(action, self._texts, key)
        self._actions[f"menu.settings.language.{self._texts.language}"].setChecked(True)

    def _build_site_picker(self) -> None:
        self.site_bar = QToolBar()
        self.site_bar.setObjectName("sites")
        self.site_label = QLabel()
        self.site_box = QComboBox()
        self.site_box.currentTextChanged.connect(self.load_site)
        self.site_bar.addWidget(self.site_label)
        self.site_bar.addWidget(self.site_box)
        self.addToolBar(self.site_bar)
        self.site_bar.hide()
        self._derived: dict[str, bool] = {}

    def _build_file_menu(self) -> None:
        menu = self._add_menu("menu.file", self.menuBar())
        shortcuts = {"open": "Ctrl+O", "import": "Ctrl+I", "export": "Ctrl+E"}
        slots = {"open": self._choose_project, "import": self._run_wizard, "export": self._export}
        for key, slot in slots.items():
            action = self._add_action(menu, f"menu.file.{key}", slot)
            action.setShortcut(QKeySequence(shortcuts[key]))
        self._actions["menu.file.export"].setEnabled(False)
        menu.addSeparator()
        quit_action = self._add_action(menu, "menu.file.quit", self.close)
        # StandardKey.Quit is empty on Windows; Qt maps Ctrl to Cmd on macOS.
        quit_action.setShortcut(QKeySequence("Ctrl+Q"))

    def _build_view_menu(self) -> None:
        menu = self._add_menu("menu.view", self.menuBar())
        tiles = self._add_action(menu, "menu.view.tiles", None)
        tiles.setCheckable(True)
        tiles.setChecked(self.session.is_background_on)
        tiles.toggled.connect(self._on_background_toggled)
        rows = self._add_menu(TIMELINE_MENU_KEY, menu)
        hidden = self._hidden_rows()
        for row in ROWS:
            action = self._add_action(rows, f"{TIMELINE_MENU_KEY}.{row.key}", None)
            action.setCheckable(True)
            action.setChecked(row.key not in hidden)
            action.toggled.connect(lambda _is_on: self._on_rows_chosen())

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
        self._add_action(menu, "menu.help.demo", self.open_demo)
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

    def _choose_project(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, self._texts.text("menu.file.open.label"), "", f"*{PROJECT_SUFFIX}"
        )
        if path:
            self.open_project(Path(path))

    def _run_wizard(self) -> None:
        wizard = ImportWizard(self._texts, self.project_path, self)
        if wizard.exec() and wizard.result_site:
            self.open_project(wizard.project_path, wizard.result_site)

    def _export(self) -> None:
        if self.dashboard is None:
            return
        path, _ = QFileDialog.getSaveFileName(self, self._texts.text("menu.file.export.label"))
        if not path:
            return
        try:
            written = export_view(self.dashboard, export_stem(Path(path)))
        except OSError as error:
            self._warn(self._texts.text("status.export_failed", reason=error))
            return
        folder = written[0].parent
        self.statusBar().showMessage(
            self._texts.text("status.exported", count=len(written), folder=folder)
        )

    def _on_background_toggled(self, is_on: bool) -> None:
        self.session.set_background(is_on)
        if not is_on:
            self.statusBar().clearMessage()
        if not is_on and self.dashboard is not None:
            self.dashboard.map.clear_tiles()
        self._show_tiles()

    def _row_actions(self) -> dict[str, QAction]:
        return {row.key: self._actions[f"{TIMELINE_MENU_KEY}.{row.key}"] for row in ROWS}

    def _hidden_rows(self) -> list[str]:
        value = self.session.settings.value(SETTINGS_HIDDEN_ROWS_KEY, [])
        return [value] if isinstance(value, str) else list(value or [])

    def _on_rows_chosen(self) -> None:
        """Remember the timeline rows the user hid and redraw the timeline."""
        hidden = [key for key, action in self._row_actions().items() if not action.isChecked()]
        self.session.settings.setValue(SETTINGS_HIDDEN_ROWS_KEY, hidden)
        if self.dashboard is not None:
            self.dashboard.show_timeline_rows([row.key for row in ROWS if row.key not in hidden])

    def _ask(self, key: str, **values: object) -> bool:
        answer = QMessageBox.question(
            self, self._texts.text("app.title"), self._texts.text(key, **values)
        )
        return answer == QMessageBox.StandardButton.Yes

    def _on_help_action(self, name: str) -> None:
        action = self.help_actions.get(name)
        if action is None:
            self.statusBar().showMessage(self._texts.text("status.unknown_action", name=name))
        else:
            action()

    def _warn(self, message: str) -> None:
        QMessageBox.warning(self, self._texts.text("app.title"), message)

    def _show_about(self) -> None:
        QMessageBox.about(self, self._texts.text("about.title"), self.about_text())
