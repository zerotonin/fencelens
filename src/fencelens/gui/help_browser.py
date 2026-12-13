# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — gui.help_browser                                    ║
# ║  « pictures that fit the panel »                                 ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Finds pictures beside the help pages and                        ║
# ║  shrinks them to the panel's width,                              ║
# ║  keeping their aspect ratio.                                     ║
# ╚══════════════════════════════════════════════════════════════════╝
"""The help panel's page view: pictures from the help folder, never wider than the panel."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QImageReader, QResizeEvent, QTextCursor, QTextDocument
from PySide6.QtWidgets import QTextBrowser

# Room for the frame and the vertical scroll bar.
IMAGE_MARGIN_PX = 24


class HelpBrowser(QTextBrowser):
    """A text browser that finds pictures beside the help pages and fits them to its width."""

    def __init__(self) -> None:
        super().__init__()
        self._folder = Path()

    def set_image_folder(self, folder: Path) -> None:
        """Picture paths in the pages are relative to ``folder`` (the language's help root)."""
        self._folder = folder
        self.setSearchPaths([str(folder)])

    def setMarkdown(self, markdown: str) -> None:  # noqa: N802
        super().setMarkdown(markdown)
        self.fit_images()

    def fit_images(self) -> None:
        """Shrink every picture wider than the view, keeping its aspect ratio."""
        room = max(self.viewport().width() - IMAGE_MARGIN_PX, 1)
        for start, length, image in find_images(self.document()):
            natural = QImageReader(str(self._folder / image.name())).size()
            if not natural.isValid():
                continue
            scale = min(1.0, room / natural.width())
            image.setWidth(natural.width() * scale)
            image.setHeight(natural.height() * scale)
            cursor = QTextCursor(self.document())
            cursor.setPosition(start)
            cursor.setPosition(start + length, QTextCursor.MoveMode.KeepAnchor)
            cursor.setCharFormat(image)

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802
        super().resizeEvent(event)
        self.fit_images()


def find_images(document: QTextDocument) -> list[tuple[int, int, object]]:
    """Position, length and image format of every picture in ``document``."""
    images = []
    block = document.begin()
    while block.isValid():
        iterator = block.begin()
        while not iterator.atEnd():
            fragment = iterator.fragment()
            if fragment.charFormat().isImageFormat():
                images.append(
                    (fragment.position(), fragment.length(), fragment.charFormat().toImageFormat())
                )
            iterator += 1
        block = block.next()
    return images
