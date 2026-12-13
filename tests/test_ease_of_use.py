# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_ease_of_use                                    ║
# ║  « nothing unexplained, no key unlisted »                        ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Tooltip and help link on every control of                       ║
# ║  the window and the wizard; every shortcut                       ║
# ║  in the keyboard table of each language.                         ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Every control explains itself, and every shortcut is in the help."""

from __future__ import annotations

import re
import sys

import pytest
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (
    QAbstractButton,
    QAbstractItemView,
    QAbstractSlider,
    QAbstractSpinBox,
    QComboBox,
    QDockWidget,
    QGraphicsView,
    QHeaderView,
    QLineEdit,
    QScrollBar,
    QTextBrowser,
    QWidget,
    QWizard,
)

from fencelens.constants import LANGUAGES
from fencelens.gui.import_wizard import ImportWizard
from fencelens.help_catalog import HelpCatalog
from fencelens.help_search import split_sections
from fencelens.i18n import TextCatalog
from qt_helpers import wait_for_jobs

CONTROLS = (
    QAbstractButton,
    QAbstractItemView,
    QAbstractSlider,
    QAbstractSpinBox,
    QComboBox,
    QGraphicsView,  # the map and the timeline (pyqtgraph)
    QLineEdit,
    QTextBrowser,
)
# Parts Qt builds inside a control: the control's own tip covers them.
QT_PARTS = (QAbstractSpinBox, QComboBox, QLineEdit)
# First table column: keys separated by " / ", optionally "(<key> on/unter macOS)".
TABLE_ROW = re.compile(r"^\|\s*(?P<keys>[^|(]+?)\s*(?:\((?P<mac>\S+) [^)]*\))?\s*\|")
# Key names as the keyboard table of each language writes them.
KEY_NAMES = {
    "en": {},
    "de": {
        "Ctrl": "Strg",
        "Shift": "Umschalt",
        "Space": "Leertaste",
        "Left": "Pfeil links",
        "Right": "Pfeil rechts",
        "Home": "Pos1",
    },
}


@pytest.fixture
def opened(window, project_path, answers):
    window.open_project(project_path)
    wait_for_jobs()
    window.show()
    return window


def is_explained(target: QWidget | QAction) -> bool:
    return bool(target.toolTip()) and 'href="help://' in target.whatsThis()


def is_qt_part(widget: QWidget) -> bool:
    """Scroll bars, headers, Qt's named helpers, and the insides of composite controls."""
    if isinstance(widget, QScrollBar | QHeaderView) or widget.objectName().startswith("qt_"):
        return True
    parent = widget.parentWidget()
    while parent is not None:
        if isinstance(parent, QT_PARTS):
            return True
        parent = parent.parentWidget()
    return False


def is_qt_action(action: QAction) -> bool:
    """Menu titles, a dock's show/hide toggle and pyqtgraph's own context menus."""
    parent = action.parent()
    if action.menu() is not None or type(parent).__module__.startswith("pyqtgraph"):
        return True
    return isinstance(parent, QDockWidget) and action is parent.toggleViewAction()


def find_unexplained(root: QWidget) -> list[str]:
    widgets = [
        widget
        for widget in root.findChildren(QWidget)
        if isinstance(widget, CONTROLS) and not is_qt_part(widget) and not is_explained(widget)
    ]
    actions = [
        action
        for action in root.findChildren(QAction)
        if action.text() and not is_qt_action(action) and not is_explained(action)
    ]
    return [f"{type(w).__name__} {w.objectName()!r}" for w in widgets] + [a.text() for a in actions]


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_control_and_action_of_the_window_explains_itself(opened, language):
    opened.set_texts(TextCatalog.load(language))
    assert find_unexplained(opened) == []


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_control_of_the_import_wizard_explains_itself(opened, language):
    wizard = ImportWizard(TextCatalog.load(language), None, opened)
    try:
        assert find_unexplained(wizard) == []
    finally:
        wizard.deleteLater()


def read_table_keys(table: str) -> set[str]:
    """Every key named in the first column: ``A / B`` rows and ``(X on macOS)`` notes split up."""
    keys = set()
    rows = [line for line in table.splitlines() if line.startswith("|")]
    for line in rows[2:]:  # after the header and its rule
        cell = TABLE_ROW.match(line)
        if cell is None:
            continue
        keys.update(name.strip() for name in cell["keys"].split(" / "))
        if cell["mac"]:
            keys.add(cell["mac"])
    return keys


def write_shortcut(sequence: str, language: str) -> set[str]:
    """How the table may write a shortcut; on macOS Qt's Ctrl is the Cmd key."""
    names = KEY_NAMES[language]
    written = "+".join(names.get(key, key) for key in sequence.split("+"))
    forms = {written}
    if sys.platform == "darwin":
        forms.add("+".join("Cmd" if key == "Ctrl" else key for key in sequence.split("+")))
    return forms


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_shortcut_is_in_the_keyboard_table(opened, language):
    sections = split_sections(HelpCatalog().read_source(language, "index"))
    table = next(section.body for section in sections if section.anchor == "keyboard")
    keys = read_table_keys(table)
    shortcuts = {
        sequence.toString(QKeySequence.SequenceFormat.PortableText)
        for action in opened.findChildren(QAction)
        for sequence in action.shortcuts()
    }
    assert len(shortcuts) >= 10
    assert sorted(s for s in shortcuts if not write_shortcut(s, language) & keys) == []


def test_table_keys_are_whole_names():
    table = (
        "| Key | Action |\n|---|---|\n"
        "| F1 (Cmd+? on macOS) | Help |\n| Ctrl+Left / Ctrl+Right | Cue |\n"
    )
    assert read_table_keys(table) == {"F1", "Cmd+?", "Ctrl+Left", "Ctrl+Right"}


@pytest.mark.parametrize("style", [QWizard.WizardStyle.AeroStyle, QWizard.WizardStyle.ClassicStyle])
def test_every_back_button_of_the_wizard_explains_itself_and_goes_back(opened, style, tmp_path):
    # Aero exists only on Windows: there button(Back) is Qt's arrow in the title bar, and
    # Qt keeps a plain Back button for when Aero is off. Elsewhere this runs Classic twice.
    wizard = ImportWizard(TextCatalog.load("en"), None, opened)
    try:
        wizard.setWizardStyle(style)
        wizard.project_page.edit.setText(str(tmp_path / "new.fencelens"))
        wizard.show()
        wizard.next()
        assert wizard.currentPage() is wizard.site_page
        assert find_unexplained(wizard) == []
        wizard.button(QWizard.WizardButton.BackButton).click()
        assert wizard.currentPage() is wizard.project_page
    finally:
        wizard.close()
        wizard.deleteLater()
