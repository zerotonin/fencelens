# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — gui.dashboard.dashboard                             ║
# ║  « everything at one time step »                                 ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Wires transport, map, panels, table and                         ║
# ║  timeline to one current step.                                   ║
# ╚══════════════════════════════════════════════════════════════════╝
"""One site played back: transport bar, map, panels, herd table and timeline.

Adapted from DaVaSus ``vf.dashboard.qt_window``; panels without data are
hidden, every control has its texts in each language.
"""

from __future__ import annotations

from collections.abc import Collection

import numpy as np
import pandas as pd
from PySide6.QtCore import QDateTime, Qt, QTimer, QTimeZone
from PySide6.QtWidgets import QGroupBox, QScrollArea, QSplitter, QVBoxLayout, QWidget

from fencelens.constants import PLAY_INTERVAL_MS
from fencelens.gui.dashboard.map_view import HerdMap
from fencelens.gui.dashboard.panels import HerdTable, InfoPanel
from fencelens.gui.dashboard.timeline import Timeline
from fencelens.gui.dashboard.transport import TransportBar
from fencelens.gui.texts import apply_tips
from fencelens.i18n import TextCatalog
from fencelens.model.vocabulary import CueKind
from fencelens.playback.rows import (
    HERD_COLUMNS,
    Panels,
    build_herd_table,
    describe_animal,
    describe_fence,
    describe_place,
    describe_space_weather,
    describe_time,
    describe_weather,
)
from fencelens.playback.series import find_next_cue
from fencelens.playback.view import SiteView

PANELS = {
    "time": describe_time,
    "fence": describe_fence,
    "weather": describe_weather,
    "space_weather": describe_space_weather,
}
SIDE_WIDTH_PX = 380
MAP_SHARE = 1
TIMELINE_SHARE = 1


class Dashboard(QWidget):
    """Plays one site; ``set_step`` moves every part to a time step."""

    def __init__(
        self, view: SiteView, texts: TextCatalog, hidden_rows: Collection[str] = ()
    ) -> None:
        super().__init__()
        self.view = view
        self.panels = Panels.build(view, texts)
        self.step = 0
        self.selected = int(np.argmax(view.cue_totals[CueKind.SOUND][-1]))
        self.transport = TransportBar(view, self)
        self.map = HerdMap(view, texts)
        self.timeline = Timeline(view, texts, hidden_rows)
        # Plots keep a readable height; when more are chosen than fit, the area scrolls.
        self.timeline_area = QScrollArea()
        self.timeline_area.setWidget(self.timeline)
        self.timeline_area.setWidgetResizable(True)
        self.timeline_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.herd_table = HerdTable(view.n_animals, lambda code: describe_place(self.panels, code))
        self.info = {key: InfoPanel() for key in (*PANELS, "animal")}
        self.boxes = {key: self._box(widget) for key, widget in self.info.items()}
        self.boxes["herd"] = self._box(self.herd_table)
        self._layout()
        # Only once parented: a widget shown without a parent opens as its own window.
        self.boxes["weather"].setVisible(view.has_weather)
        self.boxes["space_weather"].setVisible(view.has_space_weather)
        self.timeline_area.setVisible(bool(self.timeline.rows))
        self._timer = QTimer(self)
        self._timer.setInterval(PLAY_INTERVAL_MS)
        self._timer.timeout.connect(self._on_tick)
        self._connect()
        self.set_texts(texts)
        self.select_animal(self.selected)

    def set_step(self, k: int) -> None:
        """Move every part to step ``k``."""
        view = self.view
        self.step = k = int(np.clip(k, 0, view.n_steps - 1))
        self.map.show_step(k, self._trail_steps(), self.selected)
        if self.transport.follow.isChecked():
            self.map.follow_herd(k)
        for key, describe in PANELS.items():
            self.info[key].set_rows(describe(self.panels, k))
        self.info["animal"].set_rows(describe_animal(self.panels, k, self.selected))
        self.herd_table.table_model.set_rows(build_herd_table(self.panels, k))
        self.timeline.set_cursor(view.steps[k])
        self.transport.show_position(k, to_qt(view.steps[k]))

    def select_animal(self, a: int) -> None:
        self.selected = a
        self.herd_table.select_animal(a)
        self.set_step(self.step)

    def set_texts(self, texts: TextCatalog) -> None:
        """Show every text in the language of ``texts``."""
        self.panels = Panels.build(self.view, texts)
        self.transport.set_texts(texts)
        self.map.set_texts(texts)
        self.timeline.set_texts(texts)
        for key, box in self.boxes.items():
            box.setTitle(texts.text(f"dashboard.panel.{key}.label"))
            apply_tips(box, texts, f"dashboard.panel.{key}")
        apply_tips(self.herd_table, texts, "dashboard.panel.herd")
        apply_tips(self.map, texts, "dashboard.herd_map")
        apply_tips(self.timeline, texts, "dashboard.timeline_plot")
        headers = [texts.text(f"dashboard.column.{column}") for column in HERD_COLUMNS]
        separator = texts.text("report.decimal_separator")
        self.herd_table.table_model.set_headers(headers, separator)
        self.set_step(self.step)

    def show_timeline_rows(self, keys: Collection[str]) -> None:
        """Show the timeline rows in ``keys``; the timeline hides when none is left."""
        self.timeline.show_rows(keys)
        self.timeline_area.setVisible(bool(self.timeline.rows))

    def show_all(self) -> None:
        """The whole site on the map and the whole recording on the timeline."""
        self.map.show_all()
        self.timeline.show_whole_recording()

    def stop(self) -> None:
        self._timer.stop()
        self.transport.actions_by_key["play"].setChecked(False)

    def _trail_steps(self) -> int:
        step_minutes = self.view.step / pd.Timedelta(minutes=1)
        return round(self.transport.trail_minutes / step_minutes)

    def _connect(self) -> None:
        actions = self.transport.actions_by_key
        actions["play"].toggled.connect(self._on_play)
        actions["step_back"].triggered.connect(lambda: self.set_step(self.step - 1))
        actions["step_forward"].triggered.connect(lambda: self.set_step(self.step + 1))
        actions["previous_cue"].triggered.connect(lambda: self._jump_to_cue(-1))
        actions["next_cue"].triggered.connect(lambda: self._jump_to_cue(1))
        actions["show_all"].triggered.connect(self.show_all)
        self.transport.step_chosen.connect(self.set_step)
        self.transport.time_chosen.connect(self._on_time_chosen)
        self.transport.trail.currentIndexChanged.connect(lambda _: self.set_step(self.step))
        self.transport.labels.toggled.connect(self.map.set_labels_visible)
        self.map.animal_clicked.connect(self.select_animal)
        self.herd_table.animal_selected.connect(self.select_animal)
        self.timeline.time_selected.connect(self._on_epoch_chosen)

    def _on_play(self, is_playing: bool) -> None:
        if is_playing:
            self._timer.start()
        else:
            self._timer.stop()

    def _on_tick(self) -> None:
        if self.step >= self.view.n_steps - 1:
            self.stop()
            return
        self.set_step(self.step + self.transport.speed_steps)

    def _jump_to_cue(self, direction: int) -> None:
        k = find_next_cue(self.view, self.step, direction)
        if k is not None:
            self.set_step(k)

    def _on_time_chosen(self, value: QDateTime) -> None:
        self.set_step(self.view.step_of(from_qt(value)))

    def _on_epoch_chosen(self, epoch_s: float) -> None:
        self.set_step(self.view.step_of(pd.Timestamp(epoch_s, unit="s", tz="UTC")))

    def _box(self, widget: QWidget) -> QGroupBox:
        box = QGroupBox()
        QVBoxLayout(box).addWidget(widget)
        return box

    def _layout(self) -> None:
        side = QWidget()
        column = QVBoxLayout(side)
        for box in self.boxes.values():
            column.addWidget(box)
        column.addStretch()
        scroll = QScrollArea()
        scroll.setWidget(side)
        scroll.setWidgetResizable(True)
        scroll.setMinimumWidth(SIDE_WIDTH_PX)
        top = QSplitter(Qt.Orientation.Horizontal)
        top.addWidget(self.map)
        top.addWidget(scroll)
        top.setStretchFactor(0, 1)
        split = QSplitter(Qt.Orientation.Vertical)
        split.addWidget(top)
        split.addWidget(self.timeline_area)
        split.setStretchFactor(0, MAP_SHARE)
        split.setStretchFactor(1, TIMELINE_SHARE)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.transport)
        layout.addWidget(split)


def to_qt(time: pd.Timestamp) -> QDateTime:
    return QDateTime.fromMSecsSinceEpoch(int(time.timestamp() * 1000), QTimeZone.utc())


def from_qt(value: QDateTime) -> pd.Timestamp:
    return pd.Timestamp(value.toMSecsSinceEpoch(), unit="ms", tz="UTC")
