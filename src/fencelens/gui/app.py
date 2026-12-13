# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — gui.app                                             ║
# ║  « start in the language you left »                              ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  QApplication setup and icon, Qt's own                           ║
# ║  translations and the remembered language.                       ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Start the desktop app in the language the user chose, or the system's."""

from __future__ import annotations

import ctypes
import sys

from PySide6.QtCore import QLibraryInfo, QLocale, QSettings, QTranslator
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from fencelens.constants import APP_ICON, APP_NAME, SETTINGS_LANGUAGE_KEY
from fencelens.gui.window import MainWindow
from fencelens.help_catalog import HelpCatalog
from fencelens.i18n import TextCatalog, resolve_language

# Windows groups taskbar buttons by this ID; without it fencelens shows as Python.
WINDOWS_APP_ID = "fencelens.fencelens"


def main() -> int:
    """Open the main window; returns Qt's exit code."""
    set_windows_app_id()
    app = QApplication(sys.argv)
    configure_app(app)
    window = build_main_window(app, QSettings())
    window.show()
    window.welcome_once()
    return app.exec()


def configure_app(app: QApplication) -> None:
    """Name (also the settings folder) and icon, as the system shows them."""
    app.setApplicationName(APP_NAME)
    app.setOrganizationName(APP_NAME)
    # Wayland desktops take the taskbar icon from the desktop entry of this name
    # (fencelens-desktop-entry); X11, Windows and macOS use the window icon.
    app.setDesktopFileName(APP_NAME)
    app.setWindowIcon(QIcon(str(APP_ICON)))


def set_windows_app_id() -> None:
    """Give fencelens its own taskbar button and icon on Windows (before any window)."""
    if sys.platform == "win32":
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(WINDOWS_APP_ID)


def build_main_window(app: QApplication, settings: QSettings) -> MainWindow:
    """Create the window in the starting language and wire up the language menu."""
    session = LanguageSession(app, settings)
    window = MainWindow(session.load(session.initial_language()), HelpCatalog(), settings)
    window.language_requested.connect(lambda code: window.set_texts(session.choose(code)))
    return window


class LanguageSession:
    """Loads text catalogs and Qt's own translations; remembers a language the user chose.

    Until the user picks a language, nothing is stored, so fencelens keeps
    following the system language.
    """

    def __init__(self, app: QApplication, settings: QSettings) -> None:
        self._app = app
        self._settings = settings
        self._qt_translator = QTranslator()

    def initial_language(self) -> str:
        stored = self._settings.value(SETTINGS_LANGUAGE_KEY)
        ui_languages = QLocale.system().uiLanguages()
        return resolve_language(stored, ui_languages[0] if ui_languages else "")

    def choose(self, language: str) -> TextCatalog:
        """Load ``language`` and remember it for the next start."""
        texts = self.load(language)
        self._settings.setValue(SETTINGS_LANGUAGE_KEY, language)
        return texts

    def load(self, language: str) -> TextCatalog:
        """Load ``language`` and translate Qt's standard dialogs."""
        texts = TextCatalog.load(language)
        self._install_qt_translations(language)
        return texts

    def _install_qt_translations(self, language: str) -> None:
        self._app.removeTranslator(self._qt_translator)
        directory = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
        if self._qt_translator.load(f"qtbase_{language}", directory):
            self._app.installTranslator(self._qt_translator)
