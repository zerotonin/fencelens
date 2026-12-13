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


class SourceExistsError(ProjectFileError):
    """A weather or space-weather source of this label is stored already; nothing was added."""

    def __init__(self, message: str, label: str) -> None:
        super().__init__(message)
        self.label = label


def source_exists(what: str, label: str) -> SourceExistsError:
    """``what`` already has the source ``label``: say how to fetch it again."""
    return SourceExistsError(f"{what} from {label!r}; remove it first to fetch it again", label)


def cannot_write(what: str, error: Exception) -> ProjectFileError:
    """The error for a failed write: what was not stored, the reason and what to check."""
    return ProjectFileError(
        f"cannot store {what} ({error}); check that the project file is writable and not open"
        " in another program, or copy it to a folder you can write to"
    )


class FetchError(FencelensError):
    """An online source could not be reached or answered with an error."""
