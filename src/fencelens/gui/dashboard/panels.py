# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — gui.dashboard.panels                                ║
# ║  « rows and a sortable herd »                                    ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Label/value panels and the herd table.                          ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Label/value panels and the sortable herd table.

Adapted from DaVaSus ``vf.dashboard.qt_panels``.
"""

from __future__ import annotations

import math
from collections.abc import Callable

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QSortFilterProxyModel, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFormLayout,
    QHeaderView,
    QLabel,
    QTableView,
    QWidget,
)

from fencelens.gui.dashboard.style import PLACE_COLOURS
from fencelens.playback.rows import DASH, HERD_COLUMNS, Rows

PLACE_COLUMN = HERD_COLUMNS.index("place")


class InfoPanel(QWidget):
    """A form of label/value rows; rebuilt only when the labels change."""

    def __init__(self) -> None:
        super().__init__()
        self._layout = QFormLayout(self)
        self._layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        self._labels: list[str] = []
        self._values: list[QLabel] = []

    def set_rows(self, rows: Rows) -> None:
        labels = [label for label, _ in rows]
        if labels != self._labels:
            self._rebuild(labels)
        for widget, (_, value) in zip(self._values, rows, strict=True):
            widget.setText(value)

    def _rebuild(self, labels: list[str]) -> None:
        while self._layout.rowCount():
            self._layout.removeRow(0)
        self._values = []
        for label in labels:
            value = QLabel()
            value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            value.setWordWrap(True)
            self._layout.addRow(f"{label}:", value)
            self._values.append(value)
        self._labels = labels


class HerdTableModel(QAbstractTableModel):
    """Rows of ``playback.rows.build_herd_table``; row order is animal order."""

    def __init__(self, n_animals: int, describe_place: Callable[[int], str]) -> None:
        super().__init__()
        self._rows: list[list[object]] = [[""] * len(HERD_COLUMNS) for _ in range(n_animals)]
        self._headers = list(HERD_COLUMNS)
        self.describe_place = describe_place
        self.decimal_separator = "."

    def rowCount(self, _parent: QModelIndex = QModelIndex()) -> int:  # noqa: B008, N802
        return len(self._rows)

    def columnCount(self, _parent: QModelIndex = QModelIndex()) -> int:  # noqa: B008, N802
        return len(HERD_COLUMNS)

    def headerData(self, section: int, orientation: Qt.Orientation, role: int = 0) -> object:  # noqa: N802
        if role == Qt.ItemDataRole.DisplayRole and orientation == Qt.Orientation.Horizontal:
            return self._headers[section]
        return None

    def data(self, index: QModelIndex, role: int = 0) -> object:
        value = self._rows[index.row()][index.column()]
        # Rows hold "" until the first step is shown.
        is_place = index.column() == PLACE_COLUMN and isinstance(value, int)
        if role == Qt.ItemDataRole.DisplayRole:
            if is_place:
                return self.describe_place(value)
            return format_cell(value).replace(".", self.decimal_separator)
        if role == Qt.ItemDataRole.UserRole:
            return value
        if role == Qt.ItemDataRole.DecorationRole and is_place:
            return QColor(PLACE_COLOURS[int(value)])
        return None

    def set_headers(self, headers: list[str], decimal_separator: str) -> None:
        """Column titles and the decimal separator of the current language."""
        self._headers = headers
        self.decimal_separator = decimal_separator
        self.headerDataChanged.emit(Qt.Orientation.Horizontal, 0, len(headers) - 1)

    def set_rows(self, rows: list[list[object]]) -> None:
        self._rows = rows
        last = self.index(len(rows) - 1, len(HERD_COLUMNS) - 1)
        self.dataChanged.emit(self.index(0, 0), last)


def format_cell(value: object) -> str:
    if isinstance(value, float):
        return DASH if math.isnan(value) else f"{value:g}"
    return str(value)


class HerdTable(QTableView):
    """Sortable view of the herd; emits the animal index of a clicked row."""

    animal_selected = Signal(int)

    def __init__(self, n_animals: int, describe_place: Callable[[int], str]) -> None:
        super().__init__()
        self.table_model = HerdTableModel(n_animals, describe_place)
        self._proxy = QSortFilterProxyModel()
        self._proxy.setSourceModel(self.table_model)
        self._proxy.setSortRole(Qt.ItemDataRole.UserRole)
        self.setModel(self._proxy)
        self.setSortingEnabled(True)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.verticalHeader().setVisible(False)
        self.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.clicked.connect(self._on_clicked)

    def select_animal(self, a: int) -> None:
        row = self._proxy.mapFromSource(self.table_model.index(a, 0)).row()
        self.blockSignals(True)
        self.selectRow(row)
        self.blockSignals(False)

    def _on_clicked(self, index: QModelIndex) -> None:
        self.animal_selected.emit(self._proxy.mapToSource(index).row())
