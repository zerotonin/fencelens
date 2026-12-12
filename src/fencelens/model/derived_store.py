# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — model.derived_store                                 ║
# ║  « replaced whenever measures are derived »                      ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Site inputs loaded in UTC; fence periods,                       ║
# ║  episodes, daily rows and the report stored.                     ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Load what measures are derived from, and store what they produce.

Derived tables of a site are deleted and written again in one transaction,
so a project never holds measures from two different runs.
"""

from __future__ import annotations

import json
import sqlite3

import pandas as pd

from fencelens.errors import ProjectFileError
from fencelens.model.derived import (
    DAILY_COLUMNS,
    EPISODE_COLUMNS,
    PERIOD_COLUMNS,
    DerivedSite,
    SiteInputs,
    validate_derived,
)
from fencelens.model.report import ImportReport
from fencelens.model.schema import DERIVED_SQL, DERIVED_TABLE_NAMES, run_script
from fencelens.model.series_store import load_series, load_space_weather
from fencelens.model.site import SiteInfo
from fencelens.model.writer import format_timestamps, to_sql_values

DERIVED_TABLES: dict[str, tuple[str, ...]] = {
    "fence_periods": PERIOD_COLUMNS,
    "escape_episodes": EPISODE_COLUMNS,
    "daily_measures": ("animal_id", "day", *DAILY_COLUMNS),
}
TIME_COLUMNS = ("time", "version_time", "start_time", "end_time")
SITE_ANIMALS = "SELECT animal_id FROM animals WHERE site_id = ?"


def load_site_inputs(connection: sqlite3.Connection, site_id: int, site: SiteInfo) -> SiteInputs:
    """Positions, events, fences, weather and space weather of one site."""
    sources = connection.execute(
        "SELECT source_id FROM weather_sources WHERE site_id = ?"
        " ORDER BY is_primary DESC, distance_km IS NULL, distance_km, source_id",
        (site_id,),
    ).fetchall()
    return SiteInputs(
        site=site,
        fixes=read_frame(
            connection,
            "SELECT animal_id, time, lat, lon FROM fixes WHERE animal_id IN"
            f" ({SITE_ANIMALS}) ORDER BY animal_id, time",
            site_id,
        ),
        events=read_frame(
            connection,
            "SELECT animal_id, time, kind, n_cues, fence_name FROM cue_events WHERE animal_id IN"
            f" ({SITE_ANIMALS}) ORDER BY time",
            site_id,
        ),
        fences=read_frame(
            connection,
            "SELECT fence_id, name, version_time FROM fences WHERE site_id = ?"
            " ORDER BY version_time",
            site_id,
        ),
        rings=read_frame(
            connection,
            "SELECT fence_id, kind, ring_no, coordinates FROM fence_rings"
            " JOIN fences USING (fence_id) WHERE site_id = ?",
            site_id,
        ),
        weather=tuple(load_series(connection, "weather", row[0]) for row in sources),
        space_weather=load_space_weather(connection),
    )


def read_frame(connection: sqlite3.Connection, sql: str, site_id: int) -> pd.DataFrame:
    """Rows of ``sql`` for one site, stored timestamps as UTC datetimes."""
    frame = pd.read_sql_query(sql, connection, params=(site_id,))
    for column in TIME_COLUMNS:
        if column in frame:
            frame[column] = pd.to_datetime(frame[column], utc=True, format="ISO8601")
    return frame


def store_derived(connection: sqlite3.Connection, site_id: int, derived: DerivedSite) -> None:
    """Replace the derived tables and the derive report of one site, all or nothing.

    Raises:
        ProjectFileError: If the project file cannot be written (read-only, in use, full).
    """
    validate_derived(derived)
    periods = derived.periods.assign(
        site_id=site_id, candidates=derived.periods["candidates"].map(json.dumps)
    )
    try:
        with connection:
            delete_derived(connection, site_id)
            insert_frame(connection, "fence_periods", periods[["site_id", *PERIOD_COLUMNS]])
            insert_frame(connection, "escape_episodes", derived.episodes)
            insert_frame(connection, "daily_measures", derived.daily)
            connection.execute(
                "INSERT INTO derive_reports VALUES (?, ?)", (site_id, derived.report.to_json())
            )
    except sqlite3.Error as error:
        raise ProjectFileError(
            f"cannot store the derived measures ({error}); check that the project file is"
            " writable and not open in another program, or copy it to a folder you can write to"
        ) from error


def rebuild_stale_derived(connection: sqlite3.Connection) -> bool:
    """Recreate the derived tables empty if their columns differ from this version's.

    They are results, so a new or changed measure needs no format step:
    deriving again fills them. Returns whether they were rebuilt.
    """
    if read_columns(connection) == read_expected_columns():
        return False
    drops = " ".join(f"DROP TABLE IF EXISTS {table};" for table in DERIVED_TABLE_NAMES)
    run_script(connection, drops + DERIVED_SQL)
    return True


def read_columns(connection: sqlite3.Connection) -> dict[str, list[str]]:
    return {
        table: [row[1] for row in connection.execute(f"PRAGMA table_info({table})")]
        for table in DERIVED_TABLE_NAMES
    }


def read_expected_columns() -> dict[str, list[str]]:
    scratch = sqlite3.connect(":memory:")
    try:
        scratch.executescript(DERIVED_SQL)
        return read_columns(scratch)
    finally:
        scratch.close()


def delete_derived(connection: sqlite3.Connection, site_id: int) -> None:
    connection.execute("DELETE FROM fence_periods WHERE site_id = ?", (site_id,))
    for table in ("escape_episodes", "daily_measures"):
        connection.execute(f"DELETE FROM {table} WHERE animal_id IN ({SITE_ANIMALS})", (site_id,))
    connection.execute("DELETE FROM derive_reports WHERE site_id = ?", (site_id,))


def insert_frame(connection: sqlite3.Connection, table: str, frame: pd.DataFrame) -> None:
    """Insert all rows of ``frame``; datetimes become stored timestamps, NaN becomes NULL."""
    columns = [
        format_timestamps(frame[name]) if name in TIME_COLUMNS else to_sql_values(frame[name])
        for name in frame.columns
    ]
    placeholders = ", ".join("?" * len(frame.columns))
    connection.executemany(
        f"INSERT INTO {table} ({', '.join(frame.columns)}) VALUES ({placeholders})",
        zip(*columns, strict=True),
    )


def load_derived(connection: sqlite3.Connection, site_id: int, table: str) -> pd.DataFrame:
    """A derived table of one site; per-animal tables get the animal ``label`` first.

    Raises:
        ValueError: If ``table`` is not a derived table (it is part of the SQL).
    """
    if table not in DERIVED_TABLES:
        raise ValueError(f"{table!r} is not a derived table")
    columns = ", ".join(DERIVED_TABLES[table])
    if table == "fence_periods":
        sql = f"SELECT {columns} FROM fence_periods WHERE site_id = ? ORDER BY start_time"
        frame = read_frame(connection, sql, site_id)
        frame["candidates"] = frame["candidates"].map(lambda text: tuple(json.loads(text)))
        return frame.astype({"fence_id": "Int64"})
    sql = (
        f"SELECT label, {columns} FROM {table} JOIN animals USING (animal_id)"
        f" WHERE site_id = ? ORDER BY label, {DERIVED_TABLES[table][1]}"
    )
    return read_frame(connection, sql, site_id)


def load_derive_reports(connection: sqlite3.Connection) -> list[tuple[str, ImportReport]]:
    """(site name, report) of the last derive run of every site."""
    rows = connection.execute(
        "SELECT name, report FROM derive_reports JOIN sites USING (site_id) ORDER BY name"
    )
    return [(name, ImportReport.from_json(text)) for name, text in rows]
