# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — model.project                                       ║
# ║  « one SQLite file per study »                                   ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Create, check, add sites, load tables.                          ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Project files: one SQLite file holding the imported sites of a study."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from fencelens import __version__
from fencelens.constants import SCHEMA_VERSION, ProgressCallback
from fencelens.errors import ProjectFileError
from fencelens.model.bundle import ImportBundle
from fencelens.model.report import ImportReport
from fencelens.model.schema import SCHEMA_SQL, TABLES
from fencelens.model.site import SiteInfo
from fencelens.model.writer import BundleWriter


@dataclass(frozen=True)
class ImportResult:
    """A checked import, ready to be written as one site."""

    site: SiteInfo
    bundle: ImportBundle
    report: ImportReport


class ProjectFile:
    """Open with :meth:`open`; use as a context manager to close it."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    @classmethod
    def open(cls, path: Path) -> ProjectFile:
        """Open ``path``, creating an empty project if it does not exist.

        Raises:
            ProjectFileError: If the folder is missing or the file is not a
                fencelens project of this format.
        """
        if not path.parent.is_dir():
            raise ProjectFileError(f"{path.name}: the folder {path.parent.name!r} does not exist")
        is_new = not path.exists()
        try:
            connection = sqlite3.connect(path)
        except sqlite3.Error as error:
            raise ProjectFileError(f"{path.name} cannot be opened ({error})") from error
        try:
            connection.execute("PRAGMA foreign_keys = ON")
            if is_new:
                create_schema(connection)
            else:
                validate_schema_version(connection, path)
        except sqlite3.DatabaseError as error:
            connection.close()
            raise ProjectFileError(f"{path.name} is not a fencelens project ({error})") from error
        except ProjectFileError:
            connection.close()
            raise
        return cls(connection)

    def __enter__(self) -> ProjectFile:
        return self

    def __exit__(self, *_exc_info: object) -> None:
        self._connection.close()

    def add_site(self, result: ImportResult, progress: ProgressCallback | None = None) -> None:
        """Write one import as a new site, all or nothing.

        Raises:
            ProjectFileError: If the project already has a site of that name.
        """
        if result.site.name in self.site_names():
            raise ProjectFileError(f"the project already has a site {result.site.name!r}")
        try:
            with self._connection:
                BundleWriter(self._connection, progress).write(
                    result.site, result.bundle, result.report
                )
        except sqlite3.Error as error:
            raise ProjectFileError(f"cannot write site {result.site.name!r}: {error}") from error

    def site_names(self) -> list[str]:
        """Names of the sites in the project, sorted."""
        return [row[0] for row in self._connection.execute("SELECT name FROM sites ORDER BY name")]

    def load_table(self, table: str) -> pd.DataFrame:
        """A whole table as stored (ids, text timestamps)."""
        if table not in TABLES:
            raise ValueError(f"unknown table {table!r}")
        return pd.read_sql_query(f"SELECT * FROM {table}", self._connection)

    def load_reports(self) -> list[tuple[SiteInfo, ImportReport]]:
        """(site, report) for every import, oldest first."""
        rows = self._connection.execute(
            "SELECT name, time_zone, centre_lat, centre_lon, report FROM import_reports"
            " JOIN sites USING (site_id) ORDER BY report_id"
        )
        return [
            (
                SiteInfo(name, zone, None if lat is None else (lat, lon)),
                ImportReport.from_json(text),
            )
            for name, zone, lat, lon, text in rows
        ]


def create_schema(connection: sqlite3.Connection) -> None:
    with connection:
        connection.executescript(SCHEMA_SQL)
        connection.executemany(
            "INSERT INTO meta VALUES (?, ?)",
            [("schema_version", str(SCHEMA_VERSION)), ("created_with", __version__)],
        )


def validate_schema_version(connection: sqlite3.Connection, path: Path) -> None:
    """Raise unless ``connection`` is a project of format ``SCHEMA_VERSION``."""
    try:
        row = connection.execute("SELECT value FROM meta WHERE key = 'schema_version'").fetchone()
    except sqlite3.DatabaseError:
        row = None
    if row is None:
        raise ProjectFileError(f"{path.name} is not a fencelens project")
    if int(row[0]) != SCHEMA_VERSION:
        raise ProjectFileError(
            f"{path.name} has project format {row[0]}; this fencelens reads format {SCHEMA_VERSION}"
        )


def utc_now() -> str:
    """Current time as a stored timestamp."""
    return datetime.now(UTC).isoformat(timespec="milliseconds")
