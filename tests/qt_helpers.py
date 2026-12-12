# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — qt_helpers                                          ║
# ║  « small tools for offscreen Qt »                                ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Waiting for jobs, reading panels,                               ║
# ║  a valid PNG tile.                                               ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Small helpers for the GUI tests: finished jobs, panel rows, a valid PNG."""

from __future__ import annotations

from PySide6.QtCore import QBuffer, QByteArray, QThreadPool
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication


def wait_for_jobs(rounds: int = 2) -> None:
    """Let background jobs end and their signals arrive (a job may start another)."""
    for _ in range(rounds):
        QThreadPool.globalInstance().waitForDone()
        QApplication.processEvents()


def panel(dashboard: object, key: str) -> dict[str, str]:
    """Label → value of one dashboard panel."""
    info = dashboard.info[key]
    return dict(zip(info._labels, [value.text() for value in info._values], strict=True))


def make_png() -> bytes:
    image = QImage(4, 4, QImage.Format.Format_RGBA8888)
    image.fill(0xFF00FF00)
    data = QByteArray()
    buffer = QBuffer(data)
    image.save(buffer, "PNG")
    return bytes(data)
