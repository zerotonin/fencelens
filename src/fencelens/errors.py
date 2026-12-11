# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — errors                                              ║
# ║  « say which file, which row, which value »                      ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Exceptions the user can act on.                                 ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Exceptions that tell the user which file, row and value caused a problem."""

from __future__ import annotations


class FencelensError(Exception):
    """Base class for problems the user can act on."""


class ImportFormatError(FencelensError):
    """A source file does not look the way its importer expects."""

    def __init__(self, source: str, message: str, row: int | None = None) -> None:
        where = source if row is None else f"{source}, row {row}"
        super().__init__(f"{where}: {message}")
        self.source = source
        self.row = row


class ProjectFileError(FencelensError):
    """A project file cannot be opened or written."""


class FetchError(FencelensError):
    """An online source could not be reached or answered with an error."""
