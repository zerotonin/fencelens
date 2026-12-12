# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_dashboard_panels                               ║
# ║  « numbers in the reader's language »                            ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Herd table place names, colours                                 ║
# ║  and the decimal comma.                                          ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Herd table and info panels: place names, colours, the decimal comma."""

from __future__ import annotations

from PySide6.QtCore import Qt

from fence_data import at
from fencelens.gui.dashboard.panels import HERD_COLUMNS, format_cell
from fencelens.i18n import TextCatalog

DISPLAY = Qt.ItemDataRole.DisplayRole


def cell(dashboard, row, column):
    model = dashboard.herd_table.table_model
    return model.data(model.index(row, HERD_COLUMNS.index(column)), DISPLAY)


def test_herd_table_shows_place_names_and_colours(dashboard, view):
    dashboard.set_step(view.step_of(at(20.2)))
    model = dashboard.herd_table.table_model
    place = model.index(0, HERD_COLUMNS.index("place"))
    assert model.data(place, DISPLAY) == "outside"
    assert model.data(place, Qt.ItemDataRole.DecorationRole).isValid()


def test_herd_table_follows_the_language(dashboard):
    model = dashboard.herd_table.table_model
    model.set_rows([["Ada", 0, 2.0, 1.5, 12.0, 3, 1, 0.67], ["Bea", 0, 0.0, -0.5, 4.0, 0, 0, 0.0]])
    assert cell(dashboard, 0, "success") == "0.67"
    dashboard.set_texts(TextCatalog.load("de"))
    model.set_rows([["Ada", 0, 2.0, 1.5, 12.0, 3, 1, 0.67], ["Bea", 0, 0.0, -0.5, 4.0, 0, 0, 0.0]])
    assert cell(dashboard, 0, "success") == "0,67" and cell(dashboard, 1, "depth") == "-0,5"
    header = model.headerData(0, Qt.Orientation.Horizontal, DISPLAY)
    assert header == "Tier"


def test_empty_cells_are_a_dash():
    assert format_cell(float("nan")) == "–" and format_cell(2.5) == "2.5"
