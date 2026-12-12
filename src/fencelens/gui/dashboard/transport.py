# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — gui.dashboard.transport                             ║
# ║  « play, step, jump »                                            ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Transport bar: play, steps, cues, speed,                        ║
# ║  trail, clock and slider.                                        ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Play, step, jump and choose the time: the bar above the dashboard."""

from __future__ import annotations

from PySide6.QtCore import QDateTime, Qt, QTimeZone, Signal
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateTimeEdit,
    QLabel,
    QSlider,
    QStyle,
    QToolBar,
    QWidget,
)

from fencelens.constants import (
    DEFAULT_PLAY_SPEED_INDEX,
    DEFAULT_TRAIL_INDEX,
    PLAY_INTERVAL_MS,
    PLAY_SPEEDS,
    SECONDS_PER_MINUTE,
    TRAIL_MINUTES,
)
from fencelens.gui.texts import apply_texts, apply_tips
from fencelens.i18n import TextCatalog
from fencelens.playback.view import SiteView

MILLISECONDS = 1000
# Qt's format for a time zone abbreviation (CEST, CET).
ZONE_FORMAT = "t"

ACTIONS = {
    "play": (QStyle.StandardPixmap.SP_MediaPlay, "Space"),
    "step_back": (QStyle.StandardPixmap.SP_MediaSeekBackward, "Left"),
    "step_forward": (QStyle.StandardPixmap.SP_MediaSeekForward, "Right"),
    "previous_cue": (QStyle.StandardPixmap.SP_MediaSkipBackward, "Ctrl+Left"),
    "next_cue": (QStyle.StandardPixmap.SP_MediaSkipForward, "Ctrl+Right"),
    "show_all": (QStyle.StandardPixmap.SP_DesktopIcon, "Home"),
}


class TransportBar(QToolBar):
    """Controls of the playback; the dashboard connects to ``actions`` and the signals."""

    time_chosen = Signal(QDateTime)
    step_chosen = Signal(int)

    def __init__(self, view: SiteView, parent: QWidget) -> None:
        super().__init__(parent)
        self._step_minutes = view.step.total_seconds() / SECONDS_PER_MINUTE
        self.actions_by_key: dict[str, QAction] = {}
        for key, (icon, shortcut) in ACTIONS.items():
            action = self.addAction(self.style().standardIcon(icon), "")
            action.setShortcut(QKeySequence(shortcut))
            action.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
            self.actions_by_key[key] = action
        self.actions_by_key["play"].setCheckable(True)
        self.speed = self._add_combo(["" for _ in PLAY_SPEEDS])
        self.speed.setCurrentIndex(DEFAULT_PLAY_SPEED_INDEX)
        self.trail = self._add_combo([f"{minutes} min" for minutes in TRAIL_MINUTES])
        self.trail.setCurrentIndex(DEFAULT_TRAIL_INDEX)
        self.follow = QCheckBox()
        self.labels = QCheckBox()
        self.labels.setChecked(True)
        self.addWidget(self.follow)
        self.addWidget(self.labels)
        self._zone = QTimeZone(view.site.time_zone.encode())
        self.clock = QDateTimeEdit()
        self.clock.setTimeZone(self._zone)
        self.clock.dateTimeChanged.connect(self.time_chosen.emit)
        self.addWidget(self.clock)
        # The zone abbreviation sits beside the clock: in the clock's own format
        # ("t") Qt needs about 7 ms per update, a fifth of a playback step.
        self.zone_label = QLabel()
        self.addWidget(self.zone_label)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, max(0, view.n_steps - 1))
        self.slider.valueChanged.connect(self.step_chosen.emit)
        self.addWidget(self.slider)

    @property
    def speed_steps(self) -> int:
        return PLAY_SPEEDS[self.speed.currentIndex()]

    @property
    def trail_minutes(self) -> int:
        return TRAIL_MINUTES[self.trail.currentIndex()]

    def show_position(self, k: int, time: QDateTime) -> None:
        """Move slider and clock to step ``k`` without echoing it back."""
        for widget in (self.slider, self.clock):
            widget.blockSignals(True)
        self.slider.setValue(k)
        self.clock.setDateTime(time)
        local = time.toTimeZone(self._zone)
        self.zone_label.setText(self.clock.locale().toString(local, ZONE_FORMAT))
        for widget in (self.slider, self.clock):
            widget.blockSignals(False)

    def set_texts(self, texts: TextCatalog) -> None:
        for key, action in self.actions_by_key.items():
            apply_texts(action, texts, f"dashboard.{key}")
        widgets = {
            "speed": self.speed,
            "trail": self.trail,
            "clock": self.clock,
            "zone": self.zone_label,
            "slider": self.slider,
        }
        for key, widget in widgets.items():
            apply_tips(widget, texts, f"dashboard.{key}")
        for key, box in (("follow", self.follow), ("labels", self.labels)):
            box.setText(texts.text(f"dashboard.{key}.label"))
            apply_tips(box, texts, f"dashboard.{key}")
        self.clock.setDisplayFormat(texts.text("dashboard.clock_format"))
        ticks_per_second = MILLISECONDS / PLAY_INTERVAL_MS
        for n, speed in enumerate(PLAY_SPEEDS):
            minutes = round(speed * self._step_minutes * ticks_per_second)
            self.speed.setItemText(n, texts.text("dashboard.speed_item", minutes=minutes))

    def _add_combo(self, items: list[str]) -> QComboBox:
        combo = QComboBox()
        combo.addItems(items)
        combo.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.addWidget(combo)
        return combo
