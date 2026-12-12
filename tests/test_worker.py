# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_worker                                         ║
# ║  « no signal lost »                                              ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Results, progress and instant failures                          ║
# ║  of background jobs all arrive.                                  ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Background jobs: results, errors and instant failures all arrive."""

from __future__ import annotations

from PySide6.QtCore import QObject

from fencelens.errors import ProjectFileError
from fencelens.gui.worker import Handlers, start_task
from qt_helpers import wait_for_jobs


def run(job, qapp):
    got = {"finished": [], "failed": [], "progress": []}
    handlers = Handlers(
        got["finished"].append,
        got["failed"].append,
        lambda stage, fraction: got["progress"].append((stage, fraction)),
    )
    parent = QObject()
    start_task(job, handlers, parent)
    wait_for_jobs()
    return got


def test_result_and_progress_arrive(qapp):
    def job(progress):
        progress("load", 0.5)
        return 42

    got = run(job, qapp)
    assert got["finished"] == [42] and got["progress"] == [("load", 0.5)]


def test_an_instant_failure_is_still_heard(qapp):
    def job(_progress):
        raise ProjectFileError("study.fencelens: no such project file")

    for _ in range(20):
        assert run(job, qapp)["failed"] == ["study.fencelens: no such project file"]


def test_an_unexpected_error_names_its_kind(qapp):
    def job(_progress):
        raise KeyError("site")

    assert run(job, qapp)["failed"] == ["KeyError: 'site'"]
