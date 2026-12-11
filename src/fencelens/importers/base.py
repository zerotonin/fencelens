# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — importers.base                                      ║
# ║  « detect, then read »                                           ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  What every vendor importer provides.                            ║
# ╚══════════════════════════════════════════════════════════════════╝
"""What every vendor importer provides."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from fencelens.model.bundle import ImportBundle


class Importer(Protocol):
    """A vendor format. Register new importers in ``fencelens.importers.IMPORTERS``."""

    name: str

    def detect(self, paths: list[Path]) -> float:
        """Confidence 0..1 that ``paths`` are this vendor's files, from names and headers."""
        ...

    def read(self, paths: list[Path]) -> ImportBundle:
        """Read the files into shared tables (see :mod:`fencelens.model.bundle`).

        Raises:
            ImportFormatError: Naming the file, row and value that cannot be read.
        """
        ...
