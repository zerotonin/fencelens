# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_app                                            ║
# ║  « remember only what was chosen »                               ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Language session, the language menu wiring                      ║
# ║  and the app icon.                                               ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Start-up: language session and the wiring of the language menu."""

from __future__ import annotations

import ctypes
import sys
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QSettings
from PySide6.QtGui import QAction

from fencelens.constants import SETTINGS_LANGUAGE_KEY
from fencelens.gui import app as app_module
from fencelens.gui.app import (
    WINDOWS_APP_ID,
    LanguageSession,
    build_main_window,
    set_windows_app_id,
)


@pytest.fixture
def settings(tmp_path):
    return QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)


def test_loading_a_language_does_not_store_it(qapp, settings):
    session = LanguageSession(qapp, settings)
    assert session.load("de").language == "de"
    assert settings.value(SETTINGS_LANGUAGE_KEY) is None


def test_choosing_a_language_stores_it_for_the_next_start(qapp, settings):
    session = LanguageSession(qapp, settings)
    assert session.choose("de").language == "de"
    assert settings.value(SETTINGS_LANGUAGE_KEY) == "de"
    assert session.initial_language() == "de"


def test_language_menu_switches_the_window_and_remembers_the_choice(qapp, settings):
    window = build_main_window(qapp, settings)
    assert settings.value(SETTINGS_LANGUAGE_KEY) is None
    other = "en" if window.menuBar().actions()[0].text() == "&Datei" else "de"
    action = next(a for a in window.findChildren(QAction) if a.data() == other)
    action.trigger()
    assert settings.value(SETTINGS_LANGUAGE_KEY) == other
    expected = {"de": "&Datei", "en": "&File"}[other]
    assert window.menuBar().actions()[0].text() == expected
    qapp.removeEventFilter(window)
    window.deleteLater()


def test_the_app_carries_the_logo_as_its_icon(app_with_logo):
    assert not app_with_logo.windowIcon().pixmap(16).isNull()
    assert not app_with_logo.windowIcon().pixmap(256).isNull()
    assert app_with_logo.desktopFileName() == "fencelens"


def test_main_sets_the_windows_id_before_the_app_and_the_icon_after(monkeypatch):
    calls = []

    class FakeApp:
        def __init__(self, argv):
            calls.append("app")

        def exec(self):
            return 0

    window = SimpleNamespace(
        show=lambda: calls.append("show"), welcome_once=lambda: calls.append("welcome")
    )
    monkeypatch.setattr(app_module, "set_windows_app_id", lambda: calls.append("app id"))
    monkeypatch.setattr(app_module, "QApplication", FakeApp)
    monkeypatch.setattr(app_module, "configure_app", lambda app: calls.append("configure"))
    monkeypatch.setattr(app_module, "build_main_window", lambda app, settings: window)
    assert app_module.main() == 0
    assert calls == ["app id", "app", "configure", "show", "welcome"]


def test_windows_gets_an_app_id_and_other_systems_are_left_alone(monkeypatch):
    calls = []
    shell32 = SimpleNamespace(SetCurrentProcessExplicitAppUserModelID=calls.append)
    monkeypatch.setattr(ctypes, "windll", SimpleNamespace(shell32=shell32), raising=False)
    monkeypatch.setattr(app_module.sys, "platform", "linux")
    set_windows_app_id()
    assert calls == []
    monkeypatch.setattr(app_module.sys, "platform", "win32")
    set_windows_app_id()
    assert calls == [WINDOWS_APP_ID]


@pytest.mark.skipif(sys.platform != "win32", reason="the Windows shell API")
def test_windows_reports_the_app_id_back():
    set_windows_app_id()
    app_id = ctypes.c_wchar_p()
    ctypes.windll.shell32.GetCurrentProcessExplicitAppUserModelID(ctypes.byref(app_id))
    assert app_id.value == WINDOWS_APP_ID
