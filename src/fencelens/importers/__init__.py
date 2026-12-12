# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — importers                                           ║
# ║  « pick the vendor that fits »                                   ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Registered importers and format detection.                      ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Vendor importers and the choice between them.

To add a vendor: write ``importers/vendors/<vendor>.py``, add it to ``IMPORTERS``,
add fixtures under ``tests/fixtures/vendors/<vendor>/``, a quirks test and
the help pages ``vendors/<vendor>.md`` (see the developer guide).
"""

from __future__ import annotations

from pathlib import Path

from fencelens.constants import MIN_DETECT_CONFIDENCE
from fencelens.errors import ImportFormatError
from fencelens.importers.base import Importer
from fencelens.importers.mapping import load_mapping
from fencelens.importers.vendors.eshepherd_atb import EShepherdAtbImporter
from fencelens.importers.vendors.generic_csv import GenericCsvImporter
from fencelens.importers.vendors.monil import MonilImporter

# Picked by detection. The generic CSV importer is chosen with a column
# mapping instead (fencelens-import --mapping).
IMPORTERS: tuple[Importer, ...] = (MonilImporter(), EShepherdAtbImporter())


HTML_SNIFF_BYTES = 512


def detect_importer(paths: list[Path]) -> Importer:
    """The importer that recognises ``paths`` best.

    If none is confident enough but one recognises some of the files, that
    importer is asked to read them, so its error names the file and the
    columns that do not fit.

    Raises:
        ImportFormatError: If no importer is confident enough.
    """
    validate_paths(paths)
    score, best = max(
        ((importer.detect(paths), importer) for importer in IMPORTERS), key=lambda pair: pair[0]
    )
    if score >= MIN_DETECT_CONFIDENCE:
        return best
    if score > 0:
        best.read(paths)
    names = ", ".join(path.name for path in paths)
    raise ImportFormatError(names, "no importer recognises these files")


def build_mapped_importer(mapping_path: Path) -> Importer:
    """The generic CSV importer for a saved column mapping.

    Raises:
        ImportFormatError: If the mapping cannot be read or is wrong.
    """
    return GenericCsvImporter(load_mapping(mapping_path))


def validate_paths(paths: list[Path]) -> None:
    """Raise for the first path that is not an existing file.

    Raises:
        ImportFormatError: Naming the missing file.
    """
    for path in paths:
        if not path.is_file():
            raise ImportFormatError(path.name, "file does not exist")
        if is_web_page(path):
            raise ImportFormatError(
                path.name,
                "this is a web page (HTML), not a data export; often a login or error page"
                " was saved instead of the file. Download the export again",
            )


def is_web_page(path: Path) -> bool:
    """True if the file starts like an HTML document."""
    with path.open("rb") as handle:
        start = handle.read(HTML_SNIFF_BYTES).lstrip(b"\xef\xbb\xbf \t\r\n").lower()
    return start.startswith((b"<!doctype html", b"<html"))
