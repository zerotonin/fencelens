# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — model.series_store                                  ║
# ║  « sources and rows in SQLite »                                  ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Weather and space-weather sources, the primary                  ║
# ║  source per site, loading back in UTC.                           ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Write and read weather and space-weather series in a project file.

A site's first weather source becomes its primary one; a later source
becomes primary only when asked. Space weather is one global series per
source, shared by all sites.
"""

from __future__ import annotations

import sqlite3

import pandas as pd

from fencelens.model.series import SPACE_WEATHER_COLUMNS, WEATHER_COLUMNS, SeriesImport
from fencelens.model.writer import format_timestamps, to_sql_values

SERIES_TABLES = ("weather", "space_weather")
SOURCE_FIELDS = (
    "provider",
    "label",
    "interval_minutes",
    "licence",
    "attribution",
    "request",
    "fetched_at",
    "report",
)


def insert_weather(connection: sqlite3.Connection, site_id: int, series: SeriesImport) -> int:
    """Insert a weather source and its rows; returns the source id."""
    bundle = series.bundle
    source = bundle.source
    has_primary = connection.execute(
        "SELECT 1 FROM weather_sources WHERE site_id = ? AND is_primary = 1", (site_id,)
    ).fetchone()
    lat, lon = source.position or (None, None)
    columns = ", ".join(SOURCE_FIELDS)
    cursor = connection.execute(
        f"INSERT INTO weather_sources (site_id, {columns}, station_id, lat, lon, distance_km,"
        f" is_primary) VALUES (?, {', '.join('?' * len(SOURCE_FIELDS))}, ?, ?, ?, ?, ?)",
        (
            site_id,
            *source_values(series),
            source.station_id,
            lat,
            lon,
            source.distance_km,
            int(has_primary is None),
        ),
    )
    insert_rows(
        connection, "weather", with_source_id(bundle.table[list(WEATHER_COLUMNS)], cursor.lastrowid)
    )
    return int(cursor.lastrowid)


def insert_space_weather(connection: sqlite3.Connection, series: SeriesImport) -> int:
    """Insert a space-weather source and its rows; returns the source id."""
    columns = ", ".join(SOURCE_FIELDS)
    cursor = connection.execute(
        f"INSERT INTO space_weather_sources ({columns})"
        f" VALUES ({', '.join('?' * len(SOURCE_FIELDS))})",
        source_values(series),
    )
    table = series.bundle.table[list(SPACE_WEATHER_COLUMNS)]
    insert_rows(connection, "space_weather", with_source_id(table, cursor.lastrowid))
    return int(cursor.lastrowid)


def source_values(series: SeriesImport) -> tuple[object, ...]:
    source, report = series.bundle.source, series.report
    return (
        source.provider,
        source.label,
        source.interval_minutes,
        source.licence,
        source.attribution,
        source.request,
        report.created_at,
        report.to_json(),
    )


def with_source_id(frame: pd.DataFrame, source_id: int) -> pd.DataFrame:
    return frame.assign(source_id=source_id)[["source_id", *frame.columns]]


def insert_rows(connection: sqlite3.Connection, table: str, frame: pd.DataFrame) -> None:
    """Insert ``frame`` (source_id, time, values) into ``table``; NaN becomes NULL."""
    values = [to_sql_values(frame[column]) for column in frame.columns[2:]]
    rows = zip(frame["source_id"].tolist(), format_timestamps(frame["time"]), *values, strict=True)
    placeholders = ", ".join("?" * len(frame.columns))
    connection.executemany(f"INSERT INTO {table} VALUES ({placeholders})", rows)


def set_primary_weather(connection: sqlite3.Connection, site_id: int, label: str) -> None:
    """Make the source ``label`` the site's primary weather source.

    Raises:
        KeyError: If the site has no source of that label.
    """
    found = connection.execute(
        "SELECT source_id FROM weather_sources WHERE site_id = ? AND label = ?", (site_id, label)
    ).fetchone()
    if found is None:
        raise KeyError(label)
    connection.execute("UPDATE weather_sources SET is_primary = 0 WHERE site_id = ?", (site_id,))
    connection.execute("UPDATE weather_sources SET is_primary = 1 WHERE source_id = ?", found)


def remove_weather(connection: sqlite3.Connection, site_id: int, label: str) -> None:
    """Remove the source ``label`` and its rows; the next source becomes primary.

    Raises:
        KeyError: If the site has no source of that label.
    """
    found = connection.execute(
        "SELECT source_id, is_primary FROM weather_sources WHERE site_id = ? AND label = ?",
        (site_id, label),
    ).fetchone()
    if found is None:
        raise KeyError(label)
    connection.execute("DELETE FROM weather WHERE source_id = ?", (found[0],))
    connection.execute("DELETE FROM weather_sources WHERE source_id = ?", (found[0],))
    if found[1]:
        connection.execute(
            "UPDATE weather_sources SET is_primary = 1 WHERE source_id ="
            " (SELECT MIN(source_id) FROM weather_sources WHERE site_id = ?)",
            (site_id,),
        )


def remove_space_weather(connection: sqlite3.Connection, label: str) -> None:
    """Remove the space-weather source ``label`` and its rows.

    Raises:
        KeyError: If the project has no source of that label.
    """
    found = connection.execute(
        "SELECT source_id FROM space_weather_sources WHERE label = ?", (label,)
    ).fetchone()
    if found is None:
        raise KeyError(label)
    connection.execute("DELETE FROM space_weather WHERE source_id = ?", found)
    connection.execute("DELETE FROM space_weather_sources WHERE source_id = ?", found)


def load_space_weather(connection: sqlite3.Connection) -> pd.DataFrame:
    """Space weather of all sources, one row per time.

    Per value, the oldest source that has it wins, so a CSV with only Hp30
    does not hide the ap30 and Kp of a later GFZ source.
    """
    ids = [
        row[0]
        for row in connection.execute(
            "SELECT source_id FROM space_weather_sources ORDER BY source_id"
        )
    ]
    frames = [load_series(connection, "space_weather", source_id) for source_id in ids]
    if not frames:
        return load_series(connection, "space_weather", -1)
    merged = frames[0].set_index("time")
    for frame in frames[1:]:
        merged = merged.combine_first(frame.set_index("time"))
    return merged.reset_index()


def load_series(connection: sqlite3.Connection, table: str, source_id: int) -> pd.DataFrame:
    """One source's rows with UTC datetimes, sorted by time.

    Raises:
        ValueError: If ``table`` is not a series table (it is part of the SQL).
    """
    if table not in SERIES_TABLES:
        raise ValueError(f"{table!r} is not a series table")
    frame = pd.read_sql_query(
        f"SELECT * FROM {table} WHERE source_id = ? ORDER BY time",
        connection,
        params=(source_id,),
    )
    frame["time"] = pd.to_datetime(frame["time"], utc=True, format="ISO8601")
    values = frame.columns[2:]
    # A column that is NULL throughout comes back as objects, not floats.
    frame[values] = frame[values].astype(float)
    return frame.drop(columns="source_id")
