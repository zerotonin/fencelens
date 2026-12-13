# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — gui.wizard_files                                    ║
# ║  « each file listed once »                                       ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  File lists in the wizard and the page                           ║
# ║  for the collar export files.                                    ║
# ╚══════════════════════════════════════════════════════════════════╝
"""File lists in the import wizard, and the page for the collar export files."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QPushButton,
    QVBoxLayout,
    QWidget,
    QWizardPage,
)

from fencelens.errors import FencelensError
from fencelens.gui.texts import apply_tips
from fencelens.i18n import TextCatalog
from fencelens.importers import build_mapped_importer, detect_importer


def describe_page(page: QWizardPage, texts: TextCatalog, key: str) -> None:
    page.setTitle(texts.text(f"wizard.{key}.label"))
    page.setSubTitle(texts.text(f"wizard.{key}.tip"))
    apply_tips(page, texts, f"wizard.{key}")


def build_button(texts: TextCatalog, key: str, slot: Callable[[], None]) -> QPushButton:
    """A push button with the label, tips and help link of the text ``key``."""
    button = QPushButton(texts.text(f"{key}.label"))
    apply_tips(button, texts, key)
    button.clicked.connect(slot)
    return button


class FileList(QWidget):
    """A list of files with *Add files…* and *Clear*; each file is listed once."""

    changed = Signal()
    cleared = Signal()

    def __init__(self, texts: TextCatalog, key: str) -> None:
        super().__init__()
        self.texts = texts
        self.paths: list[Path] = []
        self.list = QListWidget()
        apply_tips(self.list, texts, key)
        self.buttons = QHBoxLayout()
        self.buttons.addWidget(build_button(texts, "wizard.add_files", self._add))
        self.buttons.addWidget(build_button(texts, "wizard.clear_files", self.clear))
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.addWidget(self.list)
        column.addLayout(self.buttons)

    def add_button(self, key: str, slot: Callable[[], None]) -> QPushButton:
        """Add one more button beside *Add files…* and *Clear*."""
        button = build_button(self.texts, key, slot)
        self.buttons.addWidget(button)
        return button

    def set_paths(self, paths: list[Path]) -> None:
        self.paths = list(dict.fromkeys(paths))
        self._show()

    def clear(self) -> None:
        self.paths = []
        self.cleared.emit()
        self._show()

    def _add(self) -> None:
        names, _ = QFileDialog.getOpenFileNames(self, self.texts.text("wizard.add_files.label"))
        self.set_paths([*self.paths, *(Path(name) for name in names)])

    def _show(self) -> None:
        self.list.clear()
        self.list.addItems([path.name for path in self.paths])
        self.changed.emit()


class FilesPage(QWizardPage):
    """Pick the collar export files; shows which format was recognised, or why none."""

    def __init__(self, texts: TextCatalog) -> None:
        super().__init__()
        self.texts = texts
        self.mapping: Path | None = None
        self.importer = None
        describe_page(self, texts, "files")
        self.files = FileList(texts, "wizard.files")
        self.files.add_button("wizard.mapping", self._choose_mapping)
        self.files.cleared.connect(self._forget_mapping)
        self.files.changed.connect(self._recognise)
        self.status = QLabel()
        self.status.setWordWrap(True)
        column = QVBoxLayout(self)
        column.addWidget(self.files)
        column.addWidget(self.status)

    @property
    def paths(self) -> list[Path]:
        return self.files.paths

    def isComplete(self) -> bool:  # noqa: N802
        return bool(self.paths) and self.status.property("ok") is True

    def _forget_mapping(self) -> None:
        self.mapping = None

    def _choose_mapping(self) -> None:
        name, _ = QFileDialog.getOpenFileName(
            self, self.texts.text("wizard.mapping.label"), "", "*.json"
        )
        if name:
            self.mapping = Path(name)
            self._recognise()

    def _recognise(self) -> None:
        is_ok, message = recognise_files(self.paths, self.mapping, self.texts)
        self.importer = build_mapped_importer(self.mapping) if is_ok and self.mapping else None
        self.status.setText(message)
        self.status.setProperty("ok", is_ok)
        self.completeChanged.emit()


def recognise_files(
    paths: list[Path], mapping: Path | None, texts: TextCatalog
) -> tuple[bool, str]:
    """Whether the files can be imported, and a sentence saying how or why not."""
    if not paths:
        return False, texts.text("wizard.no_files")
    try:
        if mapping is not None:
            build_mapped_importer(mapping)
            return True, texts.text("wizard.uses_mapping", mapping=mapping.name)
        importer = detect_importer(paths)
    except FencelensError as error:
        return False, texts.text("wizard.not_recognised", reason=str(error))
    return True, texts.text("wizard.recognised", importer=importer.name)
