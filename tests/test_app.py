# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_app                                            ║
# ║  « remember only what was chosen »                               ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Language session and the language menu wiring.                  ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Start-up: language session and the wiring of the language menu."""

from __future__ import annotations

import pytest
from PySide6.QtCore import QSettings
from PySide6.QtGui import QAction

from fencelens.constants import SETTINGS_LANGUAGE_KEY
from fencelens.gui.app import LanguageSession, build_main_window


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
