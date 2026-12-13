# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — gui.whats_this                                      ║
# ║  « links in the bubbles »                                        ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Follows links clicked in What's-this                            ║
# ║  bubbles until the window closes.                                ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Follow links clicked inside What's-this bubbles anywhere in the application."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QEvent, QObject, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QApplication

from fencelens.constants import HELP_SCHEME


class WhatsThisLinks(QObject):
    """Sends ``help://`` links to ``open_help`` and others to the browser, until :meth:`stop`."""

    def __init__(self, open_help: Callable[[str], None], parent: QObject) -> None:
        super().__init__(parent)
        self._open_help = open_help
        # The bubbles report link clicks to whichever widget they belong to.
        QApplication.instance().installEventFilter(self)

    def stop(self) -> None:
        """Stop watching; a closed window answers no links."""
        QApplication.instance().removeEventFilter(self)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # noqa: N802
        """Returns False so the event stays unhandled, which makes Qt close the bubble."""
        if event.type() == QEvent.Type.WhatsThisClicked:
            href = event.href()
            if href.startswith(f"{HELP_SCHEME}://"):
                self._open_help(href)
            else:
                QDesktopServices.openUrl(QUrl(href))
            return False
        return super().eventFilter(watched, event)
