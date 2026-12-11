# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — importers.files                                     ║
# ║  « which file is which »                                         ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Recognise export files by their header columns.                 ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Which file is which: recognise export files by their header columns.

A vendor describes the files it reads as *roles*, each with the columns its
header must contain. The same rules then apply to every vendor:

- A file takes the most specific role whose columns it has; a file with an
  events header that also holds the position columns is an events file.
- A file may hold two unrelated roles at once (a combined export), and a
  role without a file of its own is filled from a file that also has it.
- A file that fits no role is named together with the columns it lacks
  for the role it resembles most.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from fencelens.constants import MIN_COLUMN_SHARE
from fencelens.errors import ImportFormatError
from fencelens.importers.parsing import load_header


@dataclass(frozen=True)
class FileRoles:
    """The files of one vendor format.

    Attributes:
        vendor:   Name used in messages, e.g. ``Monil``.
        columns:  Role → header columns a file of that role must have.
        required: Roles the import cannot do without.
    """

    vendor: str
    columns: dict[str, frozenset[str]]
    required: frozenset[str]

    @classmethod
    def from_maps(cls, vendor: str, maps: dict[str, dict[str, str]]) -> FileRoles:
        """Roles from shared-name → file-column maps, as importers keep them; all required."""
        columns = {role: frozenset(column_map.values()) for role, column_map in maps.items()}
        return cls(vendor, columns, frozenset(columns))


def score_files(paths: list[Path], roles: FileRoles) -> float:
    """Detection confidence: mean over files of the best share of role columns present.

    A file counts only if it has at least ``MIN_COLUMN_SHARE`` of some role's
    columns, so a file with one renamed column still points to its vendor.
    """
    if not paths:
        return 0.0
    return sum(score_file(path, roles) for path in paths) / len(paths)


def score_file(path: Path, roles: FileRoles) -> float:
    try:
        header = set(load_header(path))
    except ImportFormatError:
        return 0.0
    share = max(len(header & columns) / len(columns) for columns in roles.columns.values())
    return share if share >= MIN_COLUMN_SHARE else 0.0


def assign_files(paths: list[Path], roles: FileRoles) -> dict[str, Path]:
    """Role → file for every role found.

    Raises:
        ImportFormatError: If a file fits no role, a role has two files, or a
            required role has none.
    """
    matches = {path: match_roles(set(load_header(path)), roles) for path in paths}
    files: dict[str, Path] = {}
    for path, (primary, _) in matches.items():
        if not primary:
            raise ImportFormatError(path.name, explain_unknown_file(path, roles))
        for role in primary:
            if role in files:
                raise ImportFormatError(path.name, f"second {role} file next to {files[role].name}")
            files[role] = path
    for path, (_, secondary) in matches.items():
        for role in secondary:
            files.setdefault(role, path)
    missing = sorted(roles.required - set(files))
    if missing:
        names = ", ".join(path.name for path in paths)
        raise ImportFormatError(names, explain_missing_role(missing[0], paths, roles))
    return files


def explain_missing_role(role: str, paths: list[Path], roles: FileRoles) -> str:
    """Name the file that comes closest to ``role`` and the columns it lacks."""
    columns = roles.columns[role]
    headers = {path: set(load_header(path)) for path in paths}
    closest = max(paths, key=lambda path: len(headers[path] & columns))
    lacking = sorted(columns - headers[closest])
    return (
        f"{roles.vendor} export lacks the {role} file; "
        f"{closest.name} comes closest but lacks the columns {lacking}"
    )


def match_roles(header: set[str], roles: FileRoles) -> tuple[list[str], list[str]]:
    """(primary, secondary) roles of a header.

    Primary roles are the most specific ones it has; a role is secondary when
    the header also has a role whose columns include all of its own.
    """
    found = [role for role, columns in roles.columns.items() if columns <= header]
    is_covered = {
        role: any(roles.columns[role] < roles.columns[other] for other in found) for role in found
    }
    primary = [role for role in found if not is_covered[role]]
    secondary = [role for role in found if is_covered[role]]
    return primary, secondary


def explain_unknown_file(path: Path, roles: FileRoles) -> str:
    """Name the role ``path`` resembles most (largest share of its columns) and what it lacks."""
    header = set(load_header(path))
    role, columns = max(
        roles.columns.items(), key=lambda item: len(header & item[1]) / len(item[1])
    )
    if not header & columns:
        return f"not a {roles.vendor} file ({', '.join(roles.columns)})"
    missing = sorted(columns - header)
    return f"not a {roles.vendor} file; as a {role} file it lacks the columns {missing}"
