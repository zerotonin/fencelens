# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — gui.worker                                          ║
# ║  « slow work off the window's thread »                           ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Jobs on Qt's thread pool; handlers are                          ║
# ║  connected before a job starts.                                  ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Run slow work (loading, deriving, importing) off the window's thread.

A job gets a progress callback and returns its result; its result, error
message or progress arrive through Qt signals on the window's thread. The
handlers are connected before the job starts, so a job that fails at once
is still heard.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal
from PySide6.QtWidgets import QApplication

from fencelens.constants import ProgressCallback
from fencelens.errors import FencelensError

Job = Callable[[ProgressCallback], object]
log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Handlers:
    """Slots for a job's result, error message and (optionally) progress."""

    finished: Callable[[object], None]
    failed: Callable[[str], None]
    progress: Callable[[str, float], None] | None = None


class Task(QObject):
    """Signals of one running job."""

    finished = Signal(object)
    failed = Signal(str)
    progress = Signal(str, float)


class Runner(QRunnable):
    def __init__(self, job: Job, task: Task) -> None:
        super().__init__()
        self.job = job
        self.task = task

    def run(self) -> None:
        try:
            result = self.job(self.task.progress.emit)
        except (FencelensError, OSError, ValueError) as error:
            self.task.failed.emit(str(error))
        except Exception as error:  # noqa: BLE001  the window must hear of every failure
            log.exception("background job failed")
            self.task.failed.emit(f"{type(error).__name__}: {error}")
        else:
            self.task.finished.emit(result)


def start_task(job: Job, handlers: Handlers, parent: QObject) -> Task:
    """Connect ``handlers``, then run ``job`` on Qt's thread pool."""
    task = Task(parent)
    task.finished.connect(handlers.finished)
    task.failed.connect(handlers.failed)
    if handlers.progress is not None:
        task.progress.connect(handlers.progress)
    QThreadPool.globalInstance().start(Runner(job, task))
    return task


def wait_for_jobs(rounds: int = 2) -> None:
    """Let background jobs end and their signals arrive (a job may start another).

    For scripts and tests that drive the window without an event loop.
    """
    for _ in range(rounds):
        QThreadPool.globalInstance().waitForDone()
        QApplication.processEvents()
