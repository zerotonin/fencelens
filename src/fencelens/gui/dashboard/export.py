# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — gui.dashboard.export                                ║
# ║  « PNG, SVG and the numbers behind them »                        ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Map and timeline as pictures, with CSV tables.                  ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Save what the dashboard shows: map and timeline as PNG + SVG, data as CSV.

SVG is written by Qt's own SVG generator (text stays text, editable in
Inkscape); pyqtgraph's SVG exporter fails on NaN-separated lines.
"""

from __future__ import annotations

from pathlib import Path

import pyqtgraph as pg
from pyqtgraph import exporters
from PySide6.QtCore import QRect, QSize
from PySide6.QtGui import QPainter
from PySide6.QtSvg import QSvgGenerator

from fencelens.gui.dashboard.dashboard import Dashboard
from fencelens.playback.series import build_step_table

EXPORT_WIDTH_PX = 2000
EXPORT_SUFFIXES = (".png", ".svg", ".csv")


def export_stem(chosen: Path) -> Path:
    """The chosen name without an export suffix; other dots stay (``trial_2026.12.01``)."""
    return chosen.with_suffix("") if chosen.suffix.lower() in EXPORT_SUFFIXES else chosen


def export_view(dashboard: Dashboard, stem: Path) -> list[Path]:
    """Write ``<stem>_map`` and ``<stem>_timeline`` (PNG, SVG, CSV); returns the files.

    With every timeline plot hidden, the timeline is written as CSV only
    (its pictures would be blank).

    Raises:
        OSError: If a file cannot be written (folder read-only, disk full).
    """
    stem.parent.mkdir(parents=True, exist_ok=True)
    parts = {
        "map": (dashboard.map, build_step_table(dashboard.view, dashboard.step)),
        "timeline": (dashboard.timeline, dashboard.timeline.series),
    }
    written = []
    for part, (widget, table) in parts.items():
        files = [stem.with_name(f"{stem.name}_{part}{suffix}") for suffix in EXPORT_SUFFIXES]
        if part == "timeline" and not dashboard.timeline.rows:
            files = files[2:]
        else:
            save_png(widget, files[0])
            save_svg(widget, files[1])
        table.to_csv(files[-1], index=part == "timeline", encoding="utf-8")
        for path in files:
            if not path.is_file():
                raise OSError(f"{path.name} could not be written to {path.parent}")
        written += files
    return written


def save_png(widget: pg.GraphicsView, path: Path) -> None:
    exporter = exporters.ImageExporter(widget.scene())
    exporter.parameters()["width"] = EXPORT_WIDTH_PX
    exporter.export(str(path))


def save_svg(widget: pg.GraphicsView, path: Path) -> None:
    size = widget.size()
    generator = QSvgGenerator()
    generator.setFileName(str(path))
    generator.setSize(QSize(size.width(), size.height()))
    generator.setViewBox(QRect(0, 0, size.width(), size.height()))
    painter = QPainter(generator)
    try:
        widget.render(painter)
    finally:
        painter.end()
