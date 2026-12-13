# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — make_screenshots                                    ║
# ║  « the demo, photographed for the help »                         ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Renders the window on the demo project                          ║
# ║  offscreen in every language into the                            ║
# ║  help's image folders; no map tiles.                             ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Render the help's screenshots from the demo project, offscreen, in every language.

Run from the checkout whose help you want to update, after a change to the
window, the texts or the demo:

    QT_QPA_PLATFORM=offscreen PYTHONPATH=src python scripts/make_screenshots.py

The pictures go to ``src/fencelens/resources/help/<language>/images/`` of
that checkout. The map background stays off, so nothing is downloaded and
the pictures hold no map tiles.
"""

from __future__ import annotations

import os
import sys
import tempfile
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

import pandas as pd
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication, QWidget

from fencelens.constants import HELP_DIR, LANGUAGES
from fencelens.demo import build_demo_project, layout
from fencelens.demo.herd import animal_name
from fencelens.gui.site_session import store_background
from fencelens.gui.window import MainWindow
from fencelens.gui.worker import wait_for_jobs
from fencelens.help_catalog import HelpCatalog
from fencelens.i18n import TextCatalog

CHECKOUT_HELP_DIR = Path(__file__).resolve().parents[1] / "src" / "fencelens" / "resources" / "help"
WINDOW_SIZE = (1280, 800)
# A moment worth showing: the first breakout from Paddock B, a quarter of an hour in.
BREAKOUT = next(escape for escape in layout.ESCAPES if escape[1] >= layout.MOVE_HOUR)
MOMENT_UTC = layout.START + pd.Timedelta(hours=BREAKOUT[1], minutes=16)
ANIMAL = animal_name(BREAKOUT[0])


def grab_window(window: MainWindow) -> QWidget:
    return window


# Picture path (relative to the language's help folder) → the widget to photograph.
PICTURES: dict[str, Callable[[MainWindow], QWidget]] = {"images/overview.png": grab_window}


def main() -> int:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    check_checkout()
    app = QApplication.instance() or QApplication(sys.argv)
    with tempfile.TemporaryDirectory() as scratch:
        project = Path(scratch) / "demo.fencelens"
        build_demo_project(project)
        for language in LANGUAGES:
            for path in render_pictures(project, language, HELP_DIR / language):
                print(f"written {path}")
    app.processEvents()
    return 0


def check_checkout() -> None:
    """Refuse to write into another checkout than the one this script belongs to."""
    if HELP_DIR.resolve() != CHECKOUT_HELP_DIR:
        raise SystemExit(
            f"fencelens is imported from {HELP_DIR.parents[2]}, not from this checkout; "
            "run with PYTHONPATH=src from the checkout's folder"
        )


def render_pictures(project: Path, language: str, folder: Path) -> list[Path]:
    """Every picture of ``PICTURES`` in ``language``, written below ``folder``."""
    written = []
    with demo_window(project, language) as window:
        for name, choose_widget in PICTURES.items():
            path = folder / name
            save_picture(choose_widget(window), path)
            written.append(path)
    return written


@contextmanager
def demo_window(project: Path, language: str) -> Iterator[MainWindow]:
    """The window on the demo at ``MOMENT_UTC`` with ``ANIMAL`` selected, settings thrown away."""
    with tempfile.TemporaryDirectory() as scratch:
        settings = QSettings(str(Path(scratch) / "settings.ini"), QSettings.Format.IniFormat)
        store_background(settings, False)
        window = MainWindow(TextCatalog.load(language), HelpCatalog(), settings)
        window.resize(*WINDOW_SIZE)
        window.open_project(project, layout.SITE_NAME)
        wait_for_jobs(4)
        dashboard = window.dashboard
        dashboard.transport.follow.setChecked(True)
        dashboard.select_animal(dashboard.view.labels.index(ANIMAL))
        dashboard.set_step(int(dashboard.view.steps.searchsorted(MOMENT_UTC)))
        window.show()
        QApplication.processEvents()
        try:
            yield window
        finally:
            window.close()
            window.deleteLater()


def save_picture(widget: QWidget, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not widget.grab().save(str(path)):
        raise OSError(f"{path} could not be written")


if __name__ == "__main__":
    sys.exit(main())
