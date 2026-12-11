# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — model.writer                                        ║
# ║  « chunk by chunk, all or nothing »                              ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Insert one bundle with id mapping and progress.                 ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Write one import bundle into an open project, in chunks, with progress."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable, Iterable

import numpy as np
import pandas as pd

from fencelens import __version__
from fencelens.constants import (
    TIMESTAMP_UNIT,
    UTC_OFFSET_SUFFIX,
    WRITE_CHUNK_ROWS,
    ProgressCallback,
)
from fencelens.model.bundle import ImportBundle
from fencelens.model.report import ImportReport
from fencelens.model.site import SiteInfo

INSERT_SQL = {
    "write_fixes": "INSERT INTO fixes VALUES (?, ?, ?, ?, ?)",
    "write_cue_events": "INSERT INTO cue_events (animal_id, time, kind, n_cues, fence_name,"
    " lat, lon, file_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
}


def format_timestamps(times: pd.Series) -> list[str]:
    """Timezone-aware datetimes as stored timestamps (see :mod:`fencelens.model.schema`)."""
    utc = times.dt.tz_convert("UTC").dt.tz_localize(None).to_numpy(f"datetime64[{TIMESTAMP_UNIT}]")
    text = np.datetime_as_string(utc, unit=TIMESTAMP_UNIT)
    return np.char.add(text, UTC_OFFSET_SUFFIX).tolist()


def to_sql_values(values: pd.Series) -> list[object]:
    """Column values for sqlite3: missing values become NULL."""
    return [None if pd.isna(value) else value for value in values.tolist()]


def ring_to_json(coordinates: tuple[tuple[float, float], ...]) -> str:
    """A ring as a JSON list of [lon, lat]; NaN is refused, it is not JSON."""
    return json.dumps([list(point) for point in coordinates], allow_nan=False)


class BundleWriter:
    """Inserts one bundle; ids of sites, animals, files and fences are mapped on the way."""

    def __init__(self, connection: sqlite3.Connection, progress: ProgressCallback | None) -> None:
        self._connection = connection
        self._progress = progress or (lambda _stage, _fraction: None)
        self._animal_ids: dict[str, int] = {}
        self._file_ids: dict[str, int] = {}

    def write(self, site: SiteInfo, bundle: ImportBundle, report: ImportReport) -> None:
        """Insert site, files, animals, fixes, events, fences and the report."""
        site_id = self._insert_site(site)
        self._insert_source_files(bundle, report)
        self._insert_animals(site_id, bundle.animals)
        self._insert_chunks("write_fixes", bundle.fixes, self._fix_rows)
        self._insert_chunks("write_cue_events", bundle.cue_events, self._event_rows)
        self._insert_fences(site_id, bundle)
        self._connection.execute(
            "INSERT INTO import_reports (site_id, report) VALUES (?, ?)",
            (site_id, report.to_json()),
        )

    def _insert_site(self, site: SiteInfo) -> int:
        centre_lat, centre_lon = site.centre if site.centre else (None, None)
        cursor = self._connection.execute(
            "INSERT INTO sites (name, time_zone, centre_lat, centre_lon) VALUES (?, ?, ?, ?)",
            (site.name, site.time_zone, centre_lat, centre_lon),
        )
        return cursor.lastrowid

    def _insert_source_files(self, bundle: ImportBundle, report: ImportReport) -> None:
        for source in bundle.source_files:
            cursor = self._connection.execute(
                "INSERT INTO source_files (name, sha256, size_bytes, importer, importer_version,"
                " imported_at) VALUES (?, ?, ?, ?, ?, ?)",
                (
                    source.name,
                    source.sha256,
                    source.size_bytes,
                    report.importer,
                    __version__,
                    report.created_at,
                ),
            )
            self._file_ids[source.name] = cursor.lastrowid

    def _insert_animals(self, site_id: int, animals: pd.DataFrame) -> None:
        collars = to_sql_values(animals["collar_id"])
        for label, collar_id in zip(animals["animal"], collars, strict=True):
            cursor = self._connection.execute(
                "INSERT INTO animals (site_id, label, collar_id) VALUES (?, ?, ?)",
                (site_id, label, collar_id),
            )
            self._animal_ids[label] = cursor.lastrowid

    def _insert_chunks(
        self, stage: str, frame: pd.DataFrame, build_rows: Callable[[pd.DataFrame], Iterable[tuple]]
    ) -> None:
        """Insert ``frame`` in chunks of ``WRITE_CHUNK_ROWS``, reporting progress per chunk."""
        n_rows = len(frame)
        for start in range(0, n_rows, WRITE_CHUNK_ROWS):
            self._progress(stage, start / n_rows)
            chunk = frame.iloc[start : start + WRITE_CHUNK_ROWS]
            self._connection.executemany(INSERT_SQL[stage], build_rows(chunk))
        self._progress(stage, 1.0)

    def _fix_rows(self, fixes: pd.DataFrame) -> Iterable[tuple]:
        return zip(
            fixes["animal"].map(self._animal_ids).tolist(),
            format_timestamps(fixes["time"]),
            fixes["lat"].tolist(),
            fixes["lon"].tolist(),
            fixes["source"].map(self._file_ids).tolist(),
            strict=True,
        )

    def _event_rows(self, events: pd.DataFrame) -> Iterable[tuple]:
        return zip(
            events["animal"].map(self._animal_ids).tolist(),
            format_timestamps(events["time"]),
            events["kind"].tolist(),
            events["n_cues"].tolist(),
            to_sql_values(events["fence_name"]),
            to_sql_values(events["lat"]),
            to_sql_values(events["lon"]),
            events["source"].map(self._file_ids).tolist(),
            strict=True,
        )

    def _insert_fences(self, site_id: int, bundle: ImportBundle) -> None:
        self._progress("write_fences", 0.0)
        fences = bundle.fences
        fence_ids = {}
        times = format_timestamps(fences["version_time"])
        for vendor_id, name, version_time, source in zip(
            fences["fence"], fences["name"], times, fences["source"], strict=True
        ):
            cursor = self._connection.execute(
                "INSERT INTO fences (site_id, vendor_id, name, version_time, file_id)"
                " VALUES (?, ?, ?, ?, ?)",
                (site_id, vendor_id, name, version_time, self._file_ids[source]),
            )
            fence_ids[vendor_id] = cursor.lastrowid
        rings = bundle.fence_rings
        rows = (
            (fence_ids[fence], kind, int(ring_no), ring_to_json(coordinates))
            for fence, kind, ring_no, coordinates in rings[
                ["fence", "kind", "ring_no", "coordinates"]
            ].itertuples(index=False)
        )
        self._connection.executemany("INSERT INTO fence_rings VALUES (?, ?, ?, ?)", rows)
        self._progress("write_fences", 1.0)
