# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — model.schema                                        ║
# ║  « the tables of a project file »                                ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  SQLite star schema with UTC text timestamps.                    ║
# ╚══════════════════════════════════════════════════════════════════╝
"""SQLite tables of a project file (star schema; see the dev plan §4).

Timestamps are TEXT in ISO 8601, UTC, with milliseconds and ``+00:00``, so
they sort as text and read without a time-zone guess.
"""

from __future__ import annotations

import sqlite3
from enum import StrEnum

from fencelens.constants import WEATHER_UNITS
from fencelens.model.derived import DAILY_COLUMNS
from fencelens.model.vocabulary import CueKind, FenceKind, FenceStatus


def check_in(column: str, vocabulary: type[StrEnum]) -> str:
    words = ", ".join(f"'{word.value}'" for word in vocabulary)
    return f"CHECK ({column} IN ({words}))"


# Shared by weather and space-weather sources: provenance and the import report.
SOURCE_COLUMNS = """provider         TEXT NOT NULL,
    label            TEXT NOT NULL,
    interval_minutes INTEGER NOT NULL CHECK (interval_minutes > 0),
    licence          TEXT NOT NULL,
    attribution      TEXT NOT NULL,
    request          TEXT NOT NULL,
    fetched_at       TEXT NOT NULL,
    report           TEXT NOT NULL"""
WEATHER_VALUE_COLUMNS = ",\n    ".join(f"{name} REAL" for name in WEATHER_UNITS)

CORE_SQL = f"""
CREATE TABLE meta (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE source_files (
    file_id          INTEGER PRIMARY KEY,
    name             TEXT NOT NULL,
    sha256           TEXT NOT NULL,
    size_bytes       INTEGER NOT NULL,
    importer         TEXT NOT NULL,
    importer_version TEXT NOT NULL,
    imported_at      TEXT NOT NULL
);
CREATE TABLE sites (
    site_id    INTEGER PRIMARY KEY,
    name       TEXT NOT NULL UNIQUE,
    time_zone  TEXT NOT NULL,
    centre_lat REAL,
    centre_lon REAL
);
CREATE TABLE animals (
    animal_id INTEGER PRIMARY KEY,
    site_id   INTEGER NOT NULL REFERENCES sites,
    label     TEXT NOT NULL,
    collar_id TEXT,
    UNIQUE (site_id, label)
);
CREATE TABLE fixes (
    animal_id INTEGER NOT NULL REFERENCES animals,
    time      TEXT NOT NULL,
    lat       REAL NOT NULL,
    lon       REAL NOT NULL,
    file_id   INTEGER NOT NULL REFERENCES source_files,
    PRIMARY KEY (animal_id, time)
) WITHOUT ROWID;
CREATE TABLE cue_events (
    event_id   INTEGER PRIMARY KEY,
    animal_id  INTEGER NOT NULL REFERENCES animals,
    time       TEXT NOT NULL,
    kind       TEXT NOT NULL {check_in("kind", CueKind)},
    n_cues     INTEGER NOT NULL DEFAULT 1 CHECK (n_cues > 0),
    fence_name TEXT,
    lat        REAL,
    lon        REAL,
    file_id    INTEGER NOT NULL REFERENCES source_files
);
CREATE INDEX cue_events_by_animal_time ON cue_events (animal_id, time);
CREATE TABLE fences (
    fence_id     INTEGER PRIMARY KEY,
    site_id      INTEGER NOT NULL REFERENCES sites,
    vendor_id    TEXT NOT NULL,
    name         TEXT NOT NULL,
    version_time TEXT NOT NULL,
    file_id      INTEGER NOT NULL REFERENCES source_files,
    UNIQUE (site_id, vendor_id)
);
CREATE TABLE fence_rings (
    fence_id    INTEGER NOT NULL REFERENCES fences,
    kind        TEXT NOT NULL {check_in("kind", FenceKind)},
    ring_no     INTEGER NOT NULL,
    coordinates TEXT NOT NULL,
    PRIMARY KEY (fence_id, kind, ring_no)
);
CREATE TABLE import_reports (
    report_id INTEGER PRIMARY KEY,
    site_id   INTEGER NOT NULL REFERENCES sites,
    report    TEXT NOT NULL
);
"""

# Added in format 3; also the upgrade from format 2.
SERIES_SQL = f"""
CREATE TABLE weather_sources (
    source_id INTEGER PRIMARY KEY,
    site_id   INTEGER NOT NULL REFERENCES sites,
    {SOURCE_COLUMNS},
    station_id  TEXT,
    lat         REAL,
    lon         REAL,
    distance_km REAL,
    is_primary  INTEGER NOT NULL DEFAULT 0 CHECK (is_primary IN (0, 1)),
    UNIQUE (site_id, label)
);
CREATE UNIQUE INDEX one_primary_weather_source ON weather_sources (site_id)
    WHERE is_primary = 1;
CREATE TABLE weather (
    source_id INTEGER NOT NULL REFERENCES weather_sources,
    time      TEXT NOT NULL,
    {WEATHER_VALUE_COLUMNS},
    PRIMARY KEY (source_id, time)
) WITHOUT ROWID;
CREATE TABLE space_weather_sources (
    source_id INTEGER PRIMARY KEY,
    {SOURCE_COLUMNS},
    UNIQUE (label)
);
CREATE TABLE space_weather (
    source_id INTEGER NOT NULL REFERENCES space_weather_sources,
    time      TEXT NOT NULL,
    hp30      REAL,
    ap30      REAL,
    kp        REAL,
    PRIMARY KEY (source_id, time)
) WITHOUT ROWID;
"""
DAILY_VALUE_COLUMNS = ",\n    ".join(f"{name} {kind}" for name, kind in DAILY_COLUMNS.items())

# Added in format 4; also the upgrade from format 3. Derived tables are
# replaced as a whole per site whenever measures are derived again.
DERIVED_SQL = f"""
CREATE TABLE fence_periods (
    period_id  INTEGER PRIMARY KEY,
    site_id    INTEGER NOT NULL REFERENCES sites,
    start_time TEXT NOT NULL,
    end_time   TEXT NOT NULL,
    status     TEXT NOT NULL {check_in("status", FenceStatus)},
    fence_name TEXT,
    fence_id   INTEGER REFERENCES fences,
    candidates TEXT NOT NULL,
    n_events   INTEGER NOT NULL
);
CREATE TABLE escape_episodes (
    animal_id   INTEGER NOT NULL REFERENCES animals,
    start_time  TEXT NOT NULL,
    end_time    TEXT NOT NULL,
    n_fixes     INTEGER NOT NULL,
    max_depth_m REAL NOT NULL,
    fence_id    INTEGER NOT NULL REFERENCES fences,
    PRIMARY KEY (animal_id, start_time)
) WITHOUT ROWID;
CREATE TABLE daily_measures (
    animal_id INTEGER NOT NULL REFERENCES animals,
    day       TEXT NOT NULL,
    {DAILY_VALUE_COLUMNS},
    PRIMARY KEY (animal_id, day)
) WITHOUT ROWID;
CREATE TABLE derive_reports (
    site_id INTEGER PRIMARY KEY REFERENCES sites,
    report  TEXT NOT NULL
);
"""
SCHEMA_SQL = CORE_SQL + SERIES_SQL + DERIVED_SQL
# Format → SQL that brings it to the next format; each step only adds tables.
# Derived tables need no format step when their columns change: they are
# rebuilt empty on opening (model.derived_store.rebuild_stale_derived).
UPGRADES: dict[int, str] = {2: SERIES_SQL, 3: DERIVED_SQL}
DERIVED_TABLE_NAMES: tuple[str, ...] = (
    "fence_periods",
    "escape_episodes",
    "daily_measures",
    "derive_reports",
)


def run_script(connection: sqlite3.Connection, sql: str) -> None:
    """Run the statements in ``sql`` as one transaction: all or nothing."""
    try:
        connection.executescript(f"BEGIN; {sql} COMMIT;")
    except sqlite3.Error:
        if connection.in_transaction:
            connection.rollback()
        raise


TABLES: tuple[str, ...] = (
    "source_files",
    "sites",
    "animals",
    "fixes",
    "cue_events",
    "fences",
    "fence_rings",
    "import_reports",
    "weather_sources",
    "weather",
    "space_weather_sources",
    "space_weather",
    "fence_periods",
    "escape_episodes",
    "daily_measures",
    "derive_reports",
)
