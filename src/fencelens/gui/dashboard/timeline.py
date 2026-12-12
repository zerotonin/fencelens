# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — gui.dashboard.timeline                              ║
# ║  « the whole recording at a glance »                             ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Hourly cues, positions, share outside,                          ║
# ║  distance walked, weather and Hp30, shaded                       ║
# ║  where the data is unsure; plots chosen.                         ║
# ╚══════════════════════════════════════════════════════════════════╝
"""The whole site on one time axis, with a cursor at the current step.

Per local hour: herd cues, share of expected positions, share of positions
outside, metres walked per animal, weather and the highest Hp30.

Adapted from DaVaSus ``vf.dashboard.qt_timeline``. Rows without data
(no weather, no space weather) are left out, and the user can hide the
others. Shading marks times when the
fence is not known for sure, GNSS precision is reduced and no animal sent
a position.
"""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass

import numpy as np
import pandas as pd
import pyqtgraph as pg
from PySide6.QtCore import Qt, Signal

from fencelens.constants import HP30_STORM_THRESHOLD, TIMELINE_BIN
from fencelens.gui.dashboard import style
from fencelens.i18n import TextCatalog
from fencelens.model.vocabulary import CueKind
from fencelens.playback.series import (
    build_timeline_series,
    find_silent_runs,
    find_storm_runs,
    find_uncertain_periods,
)
from fencelens.playback.view import SiteView

PLOT_HEIGHT_PX = 90
LEFT_AXIS_PX = 64
X_PADDING = 0.01
LEGEND_TEXT_SIZE = "8pt"
NANOSECONDS = 1e9
# A share's axis runs a little past 1 so a full hour stays visible.
SHARE_TOP = 1.05


@dataclass(frozen=True)
class Row:
    """One plot of the timeline: its text key, the series it draws and, for shares,
    a fixed top of the y axis (None: fit the data)."""

    key: str
    series: tuple[tuple[str, str], ...]
    y_top: float | None = None


ROWS = (
    Row("cues", tuple((kind.value, style.CUE_COLOURS[kind]) for kind in CueKind)),
    Row(
        "positions",
        (("position_share", style.SERIES_COLOURS["position_share"]),),
        SHARE_TOP,
    ),
    Row("outside", (("share_outside", style.SERIES_COLOURS["share_outside"]),)),
    Row("distance", (("distance_m", style.SERIES_COLOURS["distance_m"]),)),
    Row(
        "weather",
        (("air_temp", style.SERIES_COLOURS["air_temp"]), ("thi", style.SERIES_COLOURS["thi"])),
    ),
    Row("space_weather", (("hp30", style.SERIES_COLOURS["hp30"]),)),
)


def to_epoch_s(index: pd.DatetimeIndex) -> np.ndarray:
    """Seconds since 1970 whatever unit pandas stores."""
    return index.as_unit("ns").asi8 / NANOSECONDS


class SiteTimeAxis(pg.DateAxisItem):
    """Date axis in the site's time zone, summer time included.

    Ticks fall on the zone's offset at the first step; labels are converted
    exactly, so after a clock change a midnight tick reads 01:00 or 23:00.
    """

    def __init__(self, view: SiteView) -> None:
        self.zone = view.site.time_zone
        offset = view.steps[0].tz_convert(self.zone).utcoffset()
        # pyqtgraph counts the offset like time.timezone: seconds west of UTC.
        super().__init__(utcOffset=-offset.total_seconds())

    def tickStrings(self, values: list[float], scale: float, spacing: float) -> list[str]:  # noqa: N802
        spec = next((s for s in self.zoomLevel.tickSpecs if s.spacing == spacing), None)
        if spec is None:
            return super().tickStrings(values, scale, spacing)
        times = pd.to_datetime(values, unit="s", utc=True).tz_convert(self.zone)
        return [format_tick(time, spec.format) for time in times]


def format_tick(time: pd.Timestamp, pattern: str) -> str:
    """One tick label in pyqtgraph's tick format (milliseconds at most, no leading zero years)."""
    text = time.strftime(pattern)
    if "%f" in pattern:
        return text[:-3]
    return text.lstrip("0") if "%Y" in pattern else text


class Timeline(pg.GraphicsLayoutWidget):
    """Herd cues, share of positions, weather and Hp30 per bin; click to jump.

    The user chooses which rows to show; rows are rebuilt rather than hidden,
    because pyqtgraph stops passing the time range through a hidden plot.
    """

    time_selected = Signal(float)

    def __init__(self, view: SiteView, texts: TextCatalog, hidden: Collection[str] = ()) -> None:
        super().__init__()
        self.setBackground(style.BACKGROUND_COLOUR)
        self.view = view
        self._texts = texts
        self._series = build_timeline_series(view, TIMELINE_BIN)
        self._t = to_epoch_s(self._series.index)
        self._cursor_s = float(self._t[0])
        self.available = [row for row in ROWS if self._has_data(row)]
        self.rows: list[Row] = []
        self._plots: list[pg.PlotItem] = []
        self._cursors: list[pg.InfiniteLine] = []
        self._curves: dict[str, pg.PlotDataItem] = {}
        self.scene().sigMouseClicked.connect(self._on_click)
        self.show_rows([row.key for row in self.available if row.key not in hidden])

    @property
    def row_keys(self) -> list[str]:
        return [row.key for row in self.rows]

    @property
    def series(self) -> pd.DataFrame:
        return self._series

    def show_rows(self, keys: Collection[str]) -> None:
        """Draw the rows in ``keys`` that have data, keeping the time range shown."""
        x_range = self._plots[0].viewRange()[0] if self._plots else None
        self.clear()
        self._cursors.clear()
        self._curves.clear()
        self.rows = [row for row in self.available if row.key in keys]
        self._plots = [self._add_plot(n, row) for n, row in enumerate(self.rows)]
        for plot in self._plots[1:]:
            plot.setXLink(self._plots[0])
        for plot in self._plots[:-1]:
            plot.getAxis("bottom").setStyle(showValues=False)
        self._add_shading()
        if x_range is None:
            self.show_whole_recording()
        elif self._plots:
            self._plots[0].setXRange(*x_range, padding=0)
        self.setMinimumHeight(len(self._plots) * PLOT_HEIGHT_PX)
        self.set_texts(self._texts)

    def show_whole_recording(self) -> None:
        if self._plots:
            self._plots[0].setXRange(self._t[0], self._t[-1], padding=X_PADDING)

    def set_texts(self, texts: TextCatalog) -> None:
        self._texts = texts
        if not self._plots:
            return
        zone = self.view.site.time_zone
        self._plots[-1].setLabel("bottom", texts.text("dashboard.timeline.time_axis", zone=zone))
        for plot, row in zip(self._plots, self.rows, strict=True):
            plot.setLabel("left", texts.text(f"dashboard.timeline.{row.key}"))
            plot.legend.clear()
            for column, _ in row.series:
                plot.legend.addItem(self._curves[column], texts.text(f"dashboard.series.{column}"))

    def set_cursor(self, time: pd.Timestamp) -> None:
        self._cursor_s = time.timestamp()
        for cursor in self._cursors:
            cursor.blockSignals(True)
            cursor.setValue(self._cursor_s)
            cursor.blockSignals(False)

    def _has_data(self, row: Row) -> bool:
        columns = [column for column, _ in row.series if column in self._series]
        return bool(columns) and bool(self._series[columns].notna().any().any())

    def _add_plot(self, n: int, row: Row) -> pg.PlotItem:
        plot = self.addPlot(row=n, col=0, axisItems={"bottom": SiteTimeAxis(self.view)})
        plot.setMinimumHeight(PLOT_HEIGHT_PX)
        plot.setMenuEnabled(False)
        plot.hideButtons()
        plot.setMouseEnabled(x=True, y=False)
        # One width for every left axis, so the plots and their cursors line up.
        plot.getAxis("left").setWidth(LEFT_AXIS_PX)
        plot.getAxis("left").enableAutoSIPrefix(False)
        if row.y_top is not None:
            plot.setYRange(0, row.y_top)
        if row.key == "space_weather":
            line = pg.mkPen(style.INK_COLOUR, style=Qt.DotLine)
            plot.addItem(pg.InfiniteLine(HP30_STORM_THRESHOLD, angle=0, pen=line))
        legend = plot.addLegend(offset=(5, 0), labelTextColor=style.INK_COLOUR, colCount=4)
        legend.setLabelTextSize(LEGEND_TEXT_SIZE)
        legend.setBrush(pg.mkBrush(style.LEGEND_BACKGROUND))
        for column, colour in row.series:
            values = self._series[column].to_numpy(dtype=float)
            self._curves[column] = plot.plot(
                self._t, values, pen=pg.mkPen(colour, width=style.SERIES_WIDTH), connect="finite"
            )
        plot.addItem(self._add_cursor())
        return plot

    def _add_cursor(self) -> pg.InfiniteLine:
        cursor = pg.InfiniteLine(
            self._cursor_s,
            movable=True,
            pen=pg.mkPen(style.CURSOR_COLOUR, width=style.CURSOR_WIDTH),
        )
        cursor.sigDragged.connect(lambda line: self.time_selected.emit(float(line.value())))
        self._cursors.append(cursor)
        return cursor

    def _add_shading(self) -> None:
        uncertain = find_uncertain_periods(self.view)
        runs = [
            (
                style.UNCERTAIN_SHADE,
                list(zip(uncertain["start_time"], uncertain["end_time"], strict=True)),
            ),
            (style.STORM_SHADE, find_storm_runs(self.view)),
            (style.SILENT_SHADE, find_silent_runs(self.view)),
        ]
        for colour, spans in runs:
            for start, end in spans:
                for plot in self._plots:
                    region = pg.LinearRegionItem(
                        (start.timestamp(), end.timestamp()),
                        movable=False,
                        brush=pg.mkBrush(colour),
                        pen=pg.mkPen(None),
                    )
                    region.setZValue(style.SHADE_Z)
                    # Shading never changes the y range; bounds of ~200 regions per
                    # paint cost a tenth of a playback step.
                    plot.addItem(region, ignoreBounds=True)

    def _on_click(self, event: object) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            return
        for plot in self._plots:
            # The data area only: a click on the axis or its labels is not a time.
            if plot.vb.sceneBoundingRect().contains(event.scenePos()):
                self.time_selected.emit(float(plot.vb.mapSceneToView(event.scenePos()).x()))
                return
