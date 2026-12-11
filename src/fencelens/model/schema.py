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

from enum import StrEnum

from fencelens.model.vocabulary import CueKind, FenceKind


def check_in(column: str, vocabulary: type[StrEnum]) -> str:
    words = ", ".join(f"'{word.value}'" for word in vocabulary)
    return f"CHECK ({column} IN ({words}))"


SCHEMA_SQL = f"""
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

TABLES: tuple[str, ...] = (
    "source_files",
    "sites",
    "animals",
    "fixes",
    "cue_events",
    "fences",
    "fence_rings",
    "import_reports",
)
