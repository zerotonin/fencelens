# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — gui.demo_opener                                     ║
# ║  « built once, rebuilt when damaged »                            ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Opens the demo project from the user's data                     ║
# ║  folder; builds it in the background, one                        ║
# ║  build at a time, never over another project.                    ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Open the demo project: built once in the background, rebuilt when damaged."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, QStandardPaths
from PySide6.QtWidgets import QMessageBox

from fencelens.demo import DEMO_FILE_NAME, build_demo_project
from fencelens.errors import FencelensError
from fencelens.gui.site_session import read_sites
from fencelens.gui.worker import Handlers, Task, start_task
from fencelens.i18n import TextCatalog

if TYPE_CHECKING:
    from fencelens.gui.window import MainWindow


class DemoOpener(QObject):
    """Opens the demo in ``window``; one build at a time, and never over a project opened since."""

    def __init__(self, window: MainWindow) -> None:
        super().__init__(window)
        self._window = window
        self._task: Task | None = None

    def open(self, texts: TextCatalog) -> None:
        """Open the demo, building it in the user's data folder if it is missing or damaged."""
        if self._task is not None:
            return  # a build is running; it opens the demo when done
        path = find_demo_path()
        if is_usable_project(path):
            self._window.open_project(path)
            return
        status = self._window.statusBar()
        status.showMessage(texts.text("status.demo_building", folder=path.parent))
        shown = self._window.project_path
        handlers = Handlers(
            lambda _result: self._on_built(path, shown),
            lambda reason: self._on_failed(path, reason, texts),
        )
        self._task = start_task(lambda progress: build_demo_project(path, progress), handlers, self)

    def _on_built(self, path: Path, shown: Path | None) -> None:
        """Open the demo, unless the user opened another project while it was built."""
        self._task = None
        self._window.statusBar().clearMessage()
        if self._window.project_path == shown:
            self._window.open_project(path)

    def _on_failed(self, path: Path, reason: str, texts: TextCatalog) -> None:
        self._task = None
        self._window.statusBar().clearMessage()
        message = texts.text("status.demo_failed", folder=path.parent, reason=reason)
        QMessageBox.warning(self._window, texts.text("app.title"), message)


def is_usable_project(path: Path) -> bool:
    """Whether ``path`` is a project that opens; a damaged demo is simply built again."""
    try:
        read_sites(path)
    except FencelensError:
        return False
    return True


def find_demo_path() -> Path:
    """Where the demo project lives: the user's data folder for fencelens."""
    base = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)
    return Path(base) / DEMO_FILE_NAME
