# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — importers                                           ║
# ║  « pick the vendor that fits »                                   ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Registered importers and format detection.                      ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Vendor importers and the choice between them.

To add a vendor: write ``importers/<vendor>.py``, add it to ``IMPORTERS``,
add fixtures under ``tests/fixtures/vendors/<vendor>/``, a quirks test and
the help pages ``vendors/<vendor>.md`` (see the developer guide).
"""

from __future__ import annotations

from pathlib import Path

from fencelens.constants import MIN_DETECT_CONFIDENCE
from fencelens.errors import ImportFormatError
from fencelens.importers.base import Importer
from fencelens.importers.monil import MonilImporter

IMPORTERS: tuple[Importer, ...] = (MonilImporter(),)


def detect_importer(paths: list[Path]) -> Importer:
    """The importer that recognises ``paths`` best.

    If none is confident enough but one recognises some of the files, that
    importer is asked to read them, so its error names the file and the
    columns that do not fit.

    Raises:
        ImportFormatError: If no importer is confident enough.
    """
    for path in paths:
        if not path.is_file():
            raise ImportFormatError(path.name, "file does not exist")
    score, best = max(
        ((importer.detect(paths), importer) for importer in IMPORTERS), key=lambda pair: pair[0]
    )
    if score >= MIN_DETECT_CONFIDENCE:
        return best
    if score > 0:
        best.read(paths)
    names = ", ".join(path.name for path in paths)
    raise ImportFormatError(names, "no importer recognises these files")
