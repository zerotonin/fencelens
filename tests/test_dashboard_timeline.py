# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_dashboard_timeline                             ║
# ║  « local time on the axis »                                      ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Rows with data, chosen rows, clicks that                        ║
# ║  jump, local tick labels with summer time.                       ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Timeline: rows with data, rows the user chose, clicks that jump, local tick labels."""

from __future__ import annotations

import pandas as pd
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from fencelens.constants import LANGUAGES
from fencelens.gui.dashboard.axes import AxisWords, SiteTimeAxis, format_tick
from fencelens.gui.dashboard.timeline import Timeline
from fencelens.i18n import TextCatalog
from playback_data import build_view

HOUR_S = 3600


def labels_at(axis, times):
    """Hour-tick labels of ``times`` (the zoom level is chosen as when drawing)."""
    axis.zoomLevel = next(
        level
        for level in axis.zoomLevels.values()
        if any(spec.spacing == HOUR_S for spec in level.tickSpecs)
    )
    return axis.tickStrings([time.timestamp() for time in times], 1.0, HOUR_S)


def test_rows_without_data_are_left_out(qapp):
    timeline = Timeline(build_view(), TextCatalog.load("en"))
    assert "weather" not in timeline.row_keys and "cues" in timeline.row_keys
    timeline.deleteLater()


def test_axis_labels_are_local_time_with_summer_time(dashboard):
    axis = dashboard.timeline._plots[0].getAxis("bottom")
    assert isinstance(axis, SiteTimeAxis)
    june = pd.Timestamp("2026-06-01 12:00", tz="UTC")
    assert labels_at(axis, [june, june + pd.Timedelta(hours=6)])[0] == "14:00"
    january = pd.Timestamp("2026-01-15 12:00", tz="UTC")
    assert labels_at(axis, [january, january + pd.Timedelta(hours=6)])[0] == "13:00"


def test_the_axis_says_which_clock(dashboard):
    label = dashboard.timeline._plots[-1].getAxis("bottom").labelText
    assert label == "local time (Europe/Berlin)"


ENGLISH = AxisWords.from_texts(TextCatalog.load("en"))
GERMAN = AxisWords.from_texts(TextCatalog.load("de"))


def test_format_tick_follows_pyqtgraph():
    time = pd.Timestamp("2026-06-01 12:00:00.123456", tz="UTC")
    assert format_tick(time, "%H:%M:%S.%f", ENGLISH) == "12:00:00.123"
    assert format_tick(pd.Timestamp("0999-01-01"), "%Y", ENGLISH) == "999"


def test_month_and_weekday_names_follow_the_language():
    october = pd.Timestamp("2026-10-05 12:00", tz="UTC")  # a Monday
    assert format_tick(october, "%b", GERMAN) == "Okt"
    assert format_tick(october, "%a %d", GERMAN) == "Mo 05."
    assert format_tick(october, "%a %d", ENGLISH) == "Mon 05"
    assert format_tick(october, "%S.%f", GERMAN) == "00,000"


def test_value_axes_switch_to_a_decimal_comma_with_the_language(dashboard):
    axis = dashboard.timeline._plots[0].getAxis("left")
    assert axis.tickStrings([0.5, 1.0], 1.0, 0.5) == ["0.5", "1.0"]
    dashboard.set_texts(TextCatalog.load("de"))
    assert axis.tickStrings([0.5, 1.0], 1.0, 0.5) == ["0,5", "1,0"]
    dashboard.set_texts(TextCatalog.load("en"))


def test_a_click_on_a_plot_moves_the_dashboard_to_that_time(dashboard, view):
    dashboard.show()
    QApplication.processEvents()
    timeline = dashboard.timeline
    box = timeline._plots[-1].vb.sceneBoundingRect()
    point = box.topLeft() + (box.bottomRight() - box.topLeft()) * 0.75
    clicked = timeline._plots[-1].vb.mapSceneToView(point).x()
    QTest.mouseClick(
        timeline.viewport(), Qt.MouseButton.LeftButton, pos=timeline.mapFromScene(point)
    )
    expected = view.step_of(pd.Timestamp(clicked, unit="s", tz="UTC"))
    assert expected > 0 and dashboard.step == expected
    axis = timeline._plots[-1].getAxis("left").sceneBoundingRect().center()
    QTest.mouseClick(
        timeline.viewport(), Qt.MouseButton.LeftButton, pos=timeline.mapFromScene(axis)
    )
    assert dashboard.step == expected
    assert not dashboard.timeline_area.isWindow()


def test_chosen_rows_keep_the_time_range_and_line_up(dashboard):
    timeline = dashboard.timeline
    timeline._plots[0].setXRange(timeline._t[10], timeline._t[20], padding=0)
    dashboard.show_timeline_rows(["weather", "positions"])
    assert timeline.row_keys == ["positions", "weather"] and len(timeline._cursors) == 2
    shown = timeline._plots[0].viewRange()[0]
    assert abs(shown[0] - timeline._t[10]) < 1 and abs(shown[1] - timeline._t[20]) < 1
    widths = {plot.getAxis("left").minimumWidth() for plot in timeline._plots}
    assert len(widths) == 1 and all(plot.buttonsHidden for plot in timeline._plots)


def test_no_rows_hide_the_timeline_and_whole_site_shows_the_whole_recording(dashboard):
    timeline = dashboard.timeline
    timeline._plots[0].setXRange(timeline._t[10], timeline._t[20], padding=0)
    dashboard.show_all()
    shown = timeline._plots[0].viewRange()[0]
    assert shown[0] <= timeline._t[0] and shown[1] >= timeline._t[-1]
    dashboard.show_timeline_rows([])
    assert timeline.rows == [] and dashboard.timeline_area.isHidden()


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_language_names_twelve_months_and_seven_weekdays(language):
    words = AxisWords.from_texts(TextCatalog.load(language))
    assert len(words.months) == 12 and len(words.weekdays) == 7


def test_a_short_month_list_is_named_not_drawn(monkeypatch):
    texts = TextCatalog.load("en")
    real = texts.text
    monkeypatch.setattr(
        texts,
        "text",
        lambda key, **v: "Jan, Feb" if key == "dashboard.axis.months" else real(key, **v),
    )
    with pytest.raises(ValueError, match="dashboard.axis.months.*needs 12"):
        AxisWords.from_texts(texts)
