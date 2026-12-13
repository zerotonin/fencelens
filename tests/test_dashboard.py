# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_dashboard                                      ║
# ║  « one step moves every part »                                   ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Dashboard offscreen: selection, playback,                       ║
# ║  tips and the language switch.                                   ║
# ╚══════════════════════════════════════════════════════════════════╝
"""The dashboard: one step moves every part; selection, playback, texts."""

from __future__ import annotations

import re

import numpy as np

from fence_data import at
from fencelens.gui.dashboard.dashboard import Dashboard, from_qt, to_qt
from fencelens.i18n import TextCatalog
from fencelens.model.vocabulary import CueKind
from playback_data import build_view
from qt_helpers import panel


def test_set_step_moves_every_part(dashboard, view):
    k = view.step_of(at(20.2))
    dashboard.set_step(k)
    assert panel(dashboard, "animal")["Place"] == "outside"
    assert panel(dashboard, "fence")["Fence"] == "North"
    assert dashboard.transport.slider.value() == k
    assert from_qt(dashboard.transport.clock.dateTime()) == view.steps[k]
    assert dashboard.timeline._cursors[0].value() == view.steps[k].timestamp()


def test_steps_are_clipped_to_the_recording(dashboard, view):
    dashboard.set_step(-5)
    assert dashboard.step == 0
    dashboard.set_step(10**6)
    assert dashboard.step == view.n_steps - 1


def test_first_selected_animal_has_the_most_sound_cues(dashboard, view):
    assert dashboard.selected == int(np.argmax(view.cue_totals[CueKind.SOUND][-1]))


def test_clicking_a_dot_or_a_row_selects_the_animal(dashboard):
    dashboard.map.animal_clicked.emit(1)
    assert dashboard.selected == 1 and panel(dashboard, "animal")["Animal"] == "Bea"
    dashboard.herd_table.animal_selected.emit(0)
    assert panel(dashboard, "animal")["Animal"] == "Ada"


def test_play_advances_by_the_speed_and_stops_at_the_end(dashboard, view):
    actions = dashboard.transport.actions_by_key
    dashboard.set_step(0)
    actions["play"].setChecked(True)
    assert dashboard._timer.isActive()
    dashboard._on_tick()
    assert dashboard.step == dashboard.transport.speed_steps
    dashboard.set_step(view.n_steps - 1)
    dashboard._on_tick()
    assert not dashboard._timer.isActive() and not actions["play"].isChecked()


def test_step_and_cue_buttons(dashboard, view):
    actions = dashboard.transport.actions_by_key
    dashboard.set_step(view.step_of(at(5)))
    actions["step_forward"].trigger()
    assert view.steps[dashboard.step] == at(5) + view.step
    actions["next_cue"].trigger()
    assert view.steps[dashboard.step] == at(10)
    actions["previous_cue"].trigger()
    assert view.steps[dashboard.step] == at(2)


def test_choosing_a_time_jumps_there(dashboard, view):
    dashboard.transport.time_chosen.emit(to_qt(at(30)))
    assert view.steps[dashboard.step] == at(30)
    dashboard.timeline.time_selected.emit(at(40).timestamp())
    assert view.steps[dashboard.step] == at(40)


def test_panels_without_data_are_hidden(qapp):
    board = Dashboard(build_view(), TextCatalog.load("en"))
    assert board.boxes["weather"].isHidden()
    assert not board.boxes["fence"].isHidden()
    board.deleteLater()


def test_every_control_has_a_tip_and_a_help_link(dashboard):
    transport = dashboard.transport
    actions = list(transport.actions_by_key.values())
    widgets = [*dashboard.boxes.values(), transport.speed, transport.trail, transport.follow]
    widgets += [transport.labels, transport.clock, transport.slider]
    widgets += [dashboard.map, dashboard.timeline]
    for control in [*actions, *widgets]:
        assert control.toolTip(), control
        assert 'href="help://' in control.whatsThis(), control


def test_language_switch_reaches_every_part(dashboard):
    dashboard.set_texts(TextCatalog.load("de"))
    assert dashboard.boxes["fence"].title() == "Zaun"
    assert "Ortszeit" in panel(dashboard, "time")
    assert dashboard.map.toolTip().startswith("Die Herde")
    assert dashboard.transport.speed.itemText(0).endswith("min/s")


def test_german_dates_and_decimals_everywhere_the_window_shows_them(dashboard):
    german_date = re.compile(r"\d{2}\.\d{2}\.\d{4} \d{2}:\d{2}")
    dashboard.set_texts(TextCatalog.load("de"))
    try:
        assert german_date.fullmatch(dashboard.transport.clock.text())
        assert german_date.match(panel(dashboard, "time")["Ortszeit"])
        axis = dashboard.timeline._plots[0].getAxis("left")
        assert axis.tickStrings([0.5], 1.0, 0.5) == ["0,5"]
    finally:
        dashboard.set_texts(TextCatalog.load("en"))
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}", dashboard.transport.clock.text())
