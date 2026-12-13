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
from pathlib import Path

import pandas as pd

from fencelens import __version__
from fencelens.constants import SCHEMA_VERSION, ProgressCallback
from fencelens.errors import ProjectFileError, cannot_write, source_exists
from fencelens.model.bundle import ImportBundle
from fencelens.model.derived import DerivedSite, SiteInputs
from fencelens.model.derived_store import (
    load_derive_reports,
    load_derived,
    load_site_inputs,
    rebuild_stale_derived,
    store_derived,
)
from fencelens.model.report import ImportReport
from fencelens.model.schema import SCHEMA_SQL, TABLES, UPGRADES, run_script
from fencelens.model.series import SeriesImport
from fencelens.model.series_store import (
    insert_space_weather,
    insert_weather,
    load_series,
    load_space_weather,
    remove_space_weather,
    remove_weather,
    set_primary_weather,
)
from fencelens.model.site import SiteInfo
from fencelens.model.writer import BundleWriter

SPACE_WEATHER_SITE = SiteInfo("space weather", "UTC")


@dataclass(frozen=True)
class ImportResult:
    """A checked import, ready to be written as one site."""

    site: SiteInfo
    bundle: ImportBundle
    report: ImportReport


class ProjectFile:
    """Open with :meth:`open`; use as a context manager to close it."""

    def __init__(self, connection: sqlite3.Connection, is_derived_cleared: bool = False) -> None:
        self._connection = connection
        # True if this version changed the derived tables and emptied them on opening.
        self.is_derived_cleared = is_derived_cleared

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
                upgrade_schema(connection, validate_schema_version(connection, path))
            is_cleared = not is_new and rebuild_stale_derived(connection)
        except sqlite3.DatabaseError as error:
            connection.close()
            raise ProjectFileError(describe_database_error(path, error)) from error
        except ProjectFileError:
            connection.close()
            raise
        return cls(connection, is_cleared)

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

    def site_info(self, name: str) -> SiteInfo:
        """The site ``name`` with its time zone and centre.

        Raises:
            ProjectFileError: If the project has no such site.
        """
        row = self._connection.execute(
            "SELECT time_zone, centre_lat, centre_lon FROM sites WHERE name = ?", (name,)
        ).fetchone()
        if row is None:
            known = ", ".join(self.site_names()) or "none"
            raise ProjectFileError(f"the project has no site {name!r} (sites: {known})")
        zone, lat, lon = row
        return SiteInfo(name, zone, None if lat is None else (lat, lon))

    def site_period(self, name: str) -> tuple[pd.Timestamp, pd.Timestamp]:
        """First and last fix of the site ``name`` (UTC).

        Raises:
            ProjectFileError: If the project has no such site or it has no positions.
        """
        self.site_info(name)
        first, last = self._connection.execute(
            "SELECT MIN(time), MAX(time) FROM fixes JOIN animals USING (animal_id)"
            " JOIN sites USING (site_id) WHERE sites.name = ?",
            (name,),
        ).fetchone()
        if first is None:
            raise ProjectFileError(f"site {name!r} has no positions, so no study period")
        return pd.Timestamp(first), pd.Timestamp(last)

    def project_period(self) -> tuple[pd.Timestamp, pd.Timestamp]:
        """First and last fix of all sites (UTC).

        Raises:
            ProjectFileError: If the project has no fixes yet.
        """
        first, last = self._connection.execute("SELECT MIN(time), MAX(time) FROM fixes").fetchone()
        if first is None:
            raise ProjectFileError("the project has no sites with positions yet")
        return pd.Timestamp(first), pd.Timestamp(last)

    def weather_sources(self) -> pd.DataFrame:
        """Weather sources per site: label, provider, primary flag, rows, licence."""
        return pd.read_sql_query(
            "SELECT sites.name AS site, label, provider, is_primary, distance_km,"
            " (SELECT COUNT(*) FROM weather WHERE weather.source_id = s.source_id) AS rows,"
            " licence FROM weather_sources AS s JOIN sites USING (site_id)"
            " ORDER BY sites.name, s.source_id",
            self._connection,
        )

    def add_weather(self, site_name: str, series: SeriesImport, is_primary: bool = False) -> None:
        """Store a weather series for a site, all or nothing.

        The site's first source becomes its primary one; ``is_primary`` makes
        this one primary even if the site has others.

        Raises:
            SourceExistsError: If the site already has a source of that label.
            ProjectFileError: If the site is unknown or the file cannot be written.
        """
        site_id = self._site_id(site_name)
        label = series.bundle.source.label
        try:
            with self._connection:
                insert_weather(self._connection, site_id, series)
                if is_primary:
                    set_primary_weather(self._connection, site_id, label)
        except sqlite3.IntegrityError:
            raise source_exists(f"site {site_name!r} already has weather", label) from None
        except sqlite3.Error as error:
            raise cannot_write(f"weather for site {site_name!r}", error) from error

    def validate_new_weather(self, site_name: str, label: str) -> None:
        """Raise if the site already has weather from ``label``.

        Raises:
            SourceExistsError: Saying to remove the source first.
        """
        found = self._connection.execute(
            "SELECT 1 FROM weather_sources WHERE site_id = ? AND label = ?",
            (self._site_id(site_name), label),
        ).fetchone()
        if found:
            raise source_exists(f"site {site_name!r} already has weather", label)

    def set_primary_weather(self, site_name: str, label: str) -> None:
        """Make the weather source ``label`` the site's primary one.

        Raises:
            ProjectFileError: If the site or the source is unknown.
        """
        site_id = self._site_id(site_name)
        try:
            with self._connection:
                set_primary_weather(self._connection, site_id, label)
        except KeyError:
            raise ProjectFileError(f"site {site_name!r} has no weather from {label!r}") from None

    def remove_weather(self, site_name: str, label: str) -> None:
        """Remove the weather source ``label`` of a site with all its rows.

        Raises:
            ProjectFileError: If the site or the source is unknown.
        """
        site_id = self._site_id(site_name)
        try:
            with self._connection:
                remove_weather(self._connection, site_id, label)
        except KeyError:
            raise ProjectFileError(f"site {site_name!r} has no weather from {label!r}") from None

    def add_space_weather(self, series: SeriesImport) -> None:
        """Store a space-weather series for the whole project.

        Raises:
            SourceExistsError: If the project already has a source of that label.
            ProjectFileError: If the file cannot be written.
        """
        try:
            with self._connection:
                insert_space_weather(self._connection, series)
        except sqlite3.IntegrityError:
            label = series.bundle.source.label
            raise source_exists("the project already has space weather", label) from None
        except sqlite3.Error as error:
            raise cannot_write("space weather", error) from error

    def remove_space_weather(self, label: str) -> None:
        """Remove the space-weather source ``label`` with all its rows.

        Raises:
            ProjectFileError: If the project has no source of that label.
        """
        try:
            with self._connection:
                remove_space_weather(self._connection, label)
        except KeyError:
            raise ProjectFileError(f"the project has no space weather from {label!r}") from None

    def space_weather_sources(self) -> pd.DataFrame:
        """Space-weather sources: label, provider, rows, licence."""
        return pd.read_sql_query(
            "SELECT label, provider,"
            " (SELECT COUNT(*) FROM space_weather AS w WHERE w.source_id = s.source_id) AS rows,"
            " licence FROM space_weather_sources AS s ORDER BY source_id",
            self._connection,
        )

    def load_weather(self, site_name: str, label: str | None = None) -> pd.DataFrame:
        """The site's weather from ``label``, or from its primary source (empty if none)."""
        condition, value = ("label = ?", label) if label else ("is_primary = ?", 1)
        row = self._connection.execute(
            f"SELECT source_id FROM weather_sources WHERE site_id = ? AND {condition}",
            (self._site_id(site_name), value),
        ).fetchone()
        return load_series(self._connection, "weather", row[0] if row else -1)

    def load_space_weather(self) -> pd.DataFrame:
        """Space weather of all sources, one row per time (see ``series_store``)."""
        return load_space_weather(self._connection)

    def load_site_inputs(self, name: str) -> SiteInputs:
        """Everything measures of the site ``name`` are derived from."""
        return load_site_inputs(self._connection, self._site_id(name), self.site_info(name))

    def store_derived(self, name: str, derived: DerivedSite) -> None:
        """Replace the derived tables of the site ``name``."""
        store_derived(self._connection, self._site_id(name), derived)

    def load_animals(self, name: str) -> pd.DataFrame:
        """animal_id, label and collar_id of the site ``name``."""
        return pd.read_sql_query(
            "SELECT animal_id, label, collar_id FROM animals WHERE site_id = ? ORDER BY label",
            self._connection,
            params=(self._site_id(name),),
        )

    def load_derived(self, name: str, table: str) -> pd.DataFrame:
        """A derived table of the site ``name`` (empty before the first derive run)."""
        return load_derived(self._connection, self._site_id(name), table)

    def load_derive_reports(self) -> list[tuple[SiteInfo, ImportReport]]:
        """(site, report) of the last derive run of every site."""
        return [
            (self.site_info(name), report) for name, report in load_derive_reports(self._connection)
        ]

    def load_series_reports(self) -> list[tuple[SiteInfo, ImportReport]]:
        """(site, report) of every weather and space-weather source, oldest first."""
        weather = self._connection.execute(
            "SELECT sites.name, report FROM weather_sources JOIN sites USING (site_id)"
            " ORDER BY source_id"
        ).fetchall()
        space = self._connection.execute(
            "SELECT report FROM space_weather_sources ORDER BY source_id"
        ).fetchall()
        return [(self.site_info(name), ImportReport.from_json(text)) for name, text in weather] + [
            (SPACE_WEATHER_SITE, ImportReport.from_json(text)) for (text,) in space
        ]

    def _site_id(self, name: str) -> int:
        self.site_info(name)
        return self._connection.execute(
            "SELECT site_id FROM sites WHERE name = ?", (name,)
        ).fetchone()[0]


def create_schema(connection: sqlite3.Connection) -> None:
    with connection:
        connection.executescript(SCHEMA_SQL)
        connection.executemany(
            "INSERT INTO meta VALUES (?, ?)",
            [("schema_version", str(SCHEMA_VERSION)), ("created_with", __version__)],
        )


def upgrade_schema(connection: sqlite3.Connection, version: int) -> None:
    """Bring an older project to ``SCHEMA_VERSION`` in one transaction: all steps or none."""
    if version == SCHEMA_VERSION:
        return
    steps = " ".join(UPGRADES[step] for step in range(version, SCHEMA_VERSION))
    run_script(
        connection,
        f"{steps} UPDATE meta SET value = '{SCHEMA_VERSION}' WHERE key = 'schema_version';",
    )


def describe_database_error(path: Path, error: sqlite3.DatabaseError) -> str:
    """A message for an SQLite error on opening, telling a locked file from a foreign one."""
    if "locked" in str(error) or "busy" in str(error):
        return f"{path.name} is in use by another program; close it there and try again"
    if "readonly" in str(error):
        return f"{path.name} is read-only; it needs updating to this fencelens version"
    return f"{path.name} is not a fencelens project ({error})"


def validate_schema_version(connection: sqlite3.Connection, path: Path) -> int:
    """The project format of ``connection``.

    Raises:
        ProjectFileError: Unless it is ``SCHEMA_VERSION`` or one that can be upgraded.
    """
    try:
        row = connection.execute("SELECT value FROM meta WHERE key = 'schema_version'").fetchone()
    except sqlite3.OperationalError as error:
        if "no such table" not in str(error):
            raise
        row = None
    except sqlite3.DatabaseError:
        row = None
    if row is None or not str(row[0]).isdigit():
        raise ProjectFileError(f"{path.name} is not a fencelens project")
    version = int(row[0])
    if version != SCHEMA_VERSION and version not in UPGRADES:
        raise ProjectFileError(
            f"{path.name} has project format {row[0]}; this fencelens reads format"
            f" {SCHEMA_VERSION}. Open it with the fencelens version that wrote it, or a newer one"
        )
    return version
