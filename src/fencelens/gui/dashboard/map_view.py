# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — gui.dashboard.map_view                              ║
# ║  « the herd and the fence of the moment »                        ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Dots by place, trails, the active fence                         ║
# ║  version, footprint and optional map tiles.                      ║
# ╚══════════════════════════════════════════════════════════════════╝
"""The herd on the map at one step, with the fence version active then.

Adapted from DaVaSus ``vf.dashboard.qt_map``: paddock events became fence
versions, the Outside code became the place against the active fence.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pyqtgraph as pg
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPolygonF
from PySide6.QtWidgets import QGraphicsPolygonItem

from fencelens.constants import FOOTPRINT_BIN_M, MAP_PAD_M, PLAY_HOLD_MINUTES, TILE_ATTRIBUTION
from fencelens.fences.geometry import FenceShape, Place
from fencelens.gui.dashboard import style
from fencelens.i18n import TextCatalog
from fencelens.playback.series import (
    compute_footprint,
    compute_herd_snapshot,
    compute_positions,
    compute_trails,
)
from fencelens.playback.tiles import Extent, Tile
from fencelens.playback.view import SiteView

LEGEND_PLACES = (Place.INSIDE, Place.OUTSIDE, Place.EXCLUDED, Place.NO_FENCE)
ATTRIBUTION_SIZE = "8pt"


class HerdMap(pg.PlotWidget):
    """All animals at one step; click a dot to select the animal."""

    animal_clicked = Signal(int)

    def __init__(self, view: SiteView, texts: TextCatalog) -> None:
        super().__init__(background=style.BACKGROUND_COLOUR)
        self.view = view
        self.setAspectLocked(True)
        self.hideAxis("left")
        self.hideAxis("bottom")
        self.setMenuEnabled(False)
        self.hideButtons()
        self._brushes = {code: pg.mkBrush(colour) for code, colour in style.PLACE_COLOURS.items()}
        self._held = {
            code: pg.mkBrush(with_alpha(colour, style.HELD_ALPHA))
            for code, colour in style.PLACE_COLOURS.items()
        }
        self.extent = self._add_footprint()
        self._fence_items: list[QGraphicsPolygonItem] = []
        self._fence_id: int | None = None
        self._add_layers()
        self._labels = self._add_labels()
        self._legend = self.addLegend(offset=(10, 10), labelTextColor=style.INK_COLOUR)
        self._legend.setBrush(pg.mkBrush(style.LEGEND_BACKGROUND))
        self._add_scale_bar()
        self._tiles: dict[tuple[int, int, int], pg.ImageItem] = {}
        self._attribution = self._add_attribution()
        self.show_all()
        self.set_texts(texts)

    def show_all(self) -> None:
        x0, x1, y0, y1 = self.extent
        width, height = x1 - x0 + 2 * MAP_PAD_M, y1 - y0 + 2 * MAP_PAD_M
        self.setRange(QRectF(x0 - MAP_PAD_M, y0 - MAP_PAD_M, width, height), padding=0)

    def set_texts(self, texts: TextCatalog) -> None:
        """Rebuild the legend in the language of ``texts``."""
        self._legend.clear()
        for code in LEGEND_PLACES:
            sample = pg.ScatterPlotItem(
                size=style.DOT_SIZE, brush=self._brushes[code], pen=style.INK_COLOUR
            )
            self._legend.addItem(sample, texts.text(f"dashboard.place.{code.name.lower()}"))
        held = pg.ScatterPlotItem(
            size=style.DOT_SIZE, brush=self._held[Place.INSIDE], pen=style.INK_COLOUR
        )
        self._legend.addItem(held, texts.text("dashboard.map.held", minutes=PLAY_HOLD_MINUTES))
        self._legend.addItem(self._ring, texts.text("dashboard.map.selected"))
        self._legend.addItem(self._centroid, texts.text("dashboard.map.centroid"))
        if self.view.has_fences:
            self._legend.addItem(self._border, texts.text("dashboard.map.border"))
            self._legend.addItem(self._exclusion, texts.text("dashboard.map.exclusion"))

    def show_step(self, k: int, trail_steps: int, selected: int) -> None:
        """Draw step ``k`` with a trail of ``trail_steps`` and the ``selected`` animal ringed."""
        view = self.view
        self._show_fence(view, k)
        shown = compute_positions(view, k)
        x, y, has_position = shown.x, shown.y, shown.is_shown
        index = np.flatnonzero(has_position)
        brushes = [
            (self._brushes if shown.age_steps[a] == 0 else self._held)[int(shown.place[a])]
            for a in index
        ]
        self._dots.setData(x=x[index], y=y[index], data=index, brush=brushes)
        self._trails.setData(*compute_trails(view, k, trail_steps))
        is_shown = 0 <= selected < view.n_animals and has_position[selected]
        self._ring.setData(*(([x[selected]], [y[selected]]) if is_shown else ([], [])))
        herd = compute_herd_snapshot(view, k)
        has_herd = bool(np.isfinite(herd.centroid_x))
        self._centroid.setData(*(([herd.centroid_x], [herd.centroid_y]) if has_herd else ([], [])))
        for a, label in enumerate(self._labels):
            label.setVisible(bool(has_position[a]))
            if has_position[a]:
                label.setPos(float(x[a]), float(y[a]))

    def follow_herd(self, k: int) -> None:
        """Move the map so the herd centroid of step ``k`` is in the middle."""
        herd = compute_herd_snapshot(self.view, k)
        if np.isfinite(herd.centroid_x):
            centre = self.viewRect().center()
            self.getPlotItem().getViewBox().translateBy(
                x=herd.centroid_x - centre.x(), y=herd.centroid_y - centre.y()
            )

    def set_labels_visible(self, visible: bool) -> None:
        for label in self._labels:
            label.setOpacity(1.0 if visible else 0.0)

    def add_tiles(self, tiles: list[tuple[Tile, Path]]) -> None:
        """Draw map tiles under everything else, once each; unreadable files are skipped."""
        for tile, path in tiles:
            key = (tile.zoom, tile.x, tile.y)
            rgba = None if key in self._tiles else load_rgba(path)
            if rgba is None:
                continue
            image = pg.ImageItem(rgba, axisOrder="row-major")
            west, east, south, north = tile.extent
            image.setRect(QRectF(west, south, east - west, north - south))
            image.setZValue(style.TILE_Z)
            self.addItem(image)
            self._tiles[key] = image
        self._attribution.setVisible(bool(self._tiles))

    def clear_tiles(self) -> None:
        for image in self._tiles.values():
            self.removeItem(image)
        self._tiles.clear()
        self._attribution.setVisible(False)

    @property
    def n_tiles(self) -> int:
        return len(self._tiles)

    def _show_fence(self, view: SiteView, k: int) -> None:
        row = view.period_of_step[k]
        fence = view.periods["fence_id"].iloc[row] if row >= 0 else pd.NA
        fence_id = None if pd.isna(fence) else int(fence)
        if fence_id == self._fence_id:
            return
        self._fence_id = fence_id
        shape = view.shapes.get(fence_id) if fence_id is not None else None
        self._draw_shape(shape)

    def _draw_shape(self, shape: FenceShape | None) -> None:
        for item in self._fence_items:
            self.removeItem(item)
        self._fence_items = []
        self._border.setData(*join_rings(shape.borders if shape else ()))
        self._exclusion.setData(*join_rings(shape.exclusions if shape else ()))
        for ring in shape.exclusions if shape else ():
            item = QGraphicsPolygonItem(QPolygonF([QPointF(*point) for point in ring.tolist()]))
            item.setBrush(pg.mkBrush(with_alpha(style.EXCLUSION_COLOUR, style.EXCLUSION_ALPHA)))
            item.setPen(pg.mkPen(None))
            item.setZValue(style.FENCE_Z)
            self.addItem(item)
            self._fence_items.append(item)

    def _add_layers(self) -> None:
        """Fence lines, trails, dots, the selection ring and the herd centre."""
        self._border = pg.PlotDataItem(
            pen=pg.mkPen(style.BORDER_COLOUR, width=style.BORDER_WIDTH), connect="finite"
        )
        self._exclusion = pg.PlotDataItem(
            pen=pg.mkPen(style.EXCLUSION_COLOUR, width=style.BORDER_WIDTH, style=Qt.DashLine),
            connect="finite",
        )
        self._trails = pg.PlotDataItem(
            pen=pg.mkPen(style.TRAIL_COLOUR, width=style.TRAIL_WIDTH), connect="finite"
        )
        self._dots = pg.ScatterPlotItem(
            size=style.DOT_SIZE, pen=pg.mkPen(style.INK_COLOUR, width=style.DOT_EDGE_WIDTH)
        )
        self._dots.sigClicked.connect(self._on_dot_clicked)
        self._ring = pg.ScatterPlotItem(
            size=style.RING_SIZE,
            brush=None,
            pen=pg.mkPen(style.SELECTED_COLOUR, width=style.RING_WIDTH),
        )
        self._centroid = pg.ScatterPlotItem(
            size=style.CENTROID_SIZE,
            symbol="+",
            pen=pg.mkPen(style.CENTROID_COLOUR, width=style.CENTROID_WIDTH),
        )
        for item in (self._border, self._exclusion):
            item.setZValue(style.FENCE_Z + 1)
        for item in (self._border, self._exclusion, self._trails, self._dots):
            self.addItem(item)
        self.addItem(self._ring)
        self.addItem(self._centroid)

    def _on_dot_clicked(self, _item: pg.ScatterPlotItem, points: list, _event: object) -> None:
        if len(points):
            self.animal_clicked.emit(int(points[0].data()))

    def _add_footprint(self) -> Extent:
        """Faint squares wherever any animal was ever seen; returns their extent."""
        counts, extent = compute_footprint(self.view, FOOTPRINT_BIN_M)
        colour = pg.mkColor(style.FOOTPRINT_COLOUR)
        rgba = np.zeros((*counts.shape, 4), dtype=np.ubyte)
        rgba[counts > 0] = (colour.red(), colour.green(), colour.blue(), style.FOOTPRINT_ALPHA)
        image = pg.ImageItem(rgba, axisOrder="row-major")
        x0, x1, y0, y1 = extent
        image.setRect(QRectF(x0, y0, x1 - x0, y1 - y0))
        image.setZValue(style.FOOTPRINT_Z)
        self.addItem(image)
        return extent

    def _add_labels(self) -> list[pg.TextItem]:
        labels = []
        for name in self.view.labels:
            label = pg.TextItem(name, color=style.INK_COLOUR, anchor=(-0.15, 1.1))
            label.setZValue(style.LABEL_Z)
            self.addItem(label)
            labels.append(label)
        return labels

    def _add_scale_bar(self) -> None:
        bar = pg.ScaleBar(
            size=style.SCALE_BAR_M,
            suffix="m",
            brush=pg.mkBrush(style.INK_COLOUR),
            pen=pg.mkPen(style.INK_COLOUR),
        )
        bar.setParentItem(self.getPlotItem().getViewBox())
        bar.anchor((1, 1), (1, 1), offset=(-20, -20))

    def _add_attribution(self) -> pg.LabelItem:
        """The tile licence notice, bottom left; shown only while tiles are drawn."""
        label = pg.LabelItem(TILE_ATTRIBUTION, color=style.INK_COLOUR, size=ATTRIBUTION_SIZE)
        label.setParentItem(self.getPlotItem().getViewBox())
        label.anchor((0, 1), (0, 1), offset=(5, -5))
        label.setVisible(False)
        return label


def join_rings(rings: tuple[np.ndarray, ...]) -> tuple[np.ndarray, np.ndarray]:
    """Closed rings as one NaN-separated polyline."""
    if not rings:
        return np.empty(0), np.empty(0)
    gap = np.array([[np.nan, np.nan]])
    joined = np.vstack([part for ring in rings for part in (ring, gap)])
    return joined[:, 0], joined[:, 1]


def with_alpha(colour: str, alpha: int) -> QColor:
    qcolour = pg.mkColor(colour)
    qcolour.setAlpha(alpha)
    return qcolour


def load_rgba(path: Path) -> np.ndarray | None:
    """Tile PNG as (rows, cols, 4) with row 0 at the bottom (pyqtgraph y points up)."""
    image = QImage(str(path))
    if image.isNull():
        return None
    image = image.convertToFormat(QImage.Format.Format_RGBA8888)
    buffer = np.frombuffer(image.constBits(), dtype=np.ubyte)
    rgba = buffer.reshape(image.height(), image.bytesPerLine() // 4, 4)[:, : image.width()]
    return np.ascontiguousarray(rgba[::-1])
