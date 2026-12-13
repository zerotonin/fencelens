# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — gui.start_panel                                     ║
# ║  « the first click »                                             ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Import, open, demo and getting started                          ║
# ║  in a window without a project.                                  ║
# ╚══════════════════════════════════════════════════════════════════╝
"""What a window without a project offers: import, open, the demo, the guide."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCommandLinkButton,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from fencelens.gui.texts import apply_tips
from fencelens.i18n import TextCatalog

WELCOME_KEY = "welcome"
START_ACTIONS = ("import", "open", "demo", "guide")
# Command-link buttons show their description on one line, cut at the button's edge:
# the column is wide enough for START_DESCRIPTION_MAX_CHARS, and a test keeps the tips short.
START_COLUMN_WIDTH_PX = 600
START_DESCRIPTION_MAX_CHARS = 72


class StartPanel(QWidget):
    """Large buttons for the first steps; ``actions`` maps each of ``START_ACTIONS`` to a slot."""

    def __init__(self, actions: dict[str, Callable[[], None]]) -> None:
        super().__init__()
        self.heading = QLabel(alignment=Qt.AlignmentFlag.AlignCenter, wordWrap=True)
        self.buttons = {key: QCommandLinkButton() for key in START_ACTIONS}
        column = QVBoxLayout()
        column.addStretch()
        column.addWidget(self.heading)
        for key, button in self.buttons.items():
            button.clicked.connect(actions[key])
            column.addWidget(button)
        column.addStretch()
        inner = QWidget()
        inner.setLayout(column)
        # Up to the width the descriptions need; narrower windows shrink the column.
        inner.setMaximumWidth(START_COLUMN_WIDTH_PX)
        inner.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        outer = QHBoxLayout(self)
        outer.addStretch(1)
        outer.addWidget(inner, 100)
        outer.addStretch(1)

    def set_texts(self, texts: TextCatalog) -> None:
        self.heading.setText(texts.text(f"{WELCOME_KEY}.label"))
        apply_tips(self.heading, texts, WELCOME_KEY)
        apply_tips(self, texts, WELCOME_KEY)
        for key, button in self.buttons.items():
            name = f"{WELCOME_KEY}.{key}"
            button.setText(texts.text(f"{name}.label"))
            button.setDescription(texts.text(f"{name}.tip"))
            apply_tips(button, texts, name)
