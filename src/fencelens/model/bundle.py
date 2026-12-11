# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — model.bundle                                        ║
# ║  « the shared tables of one import »                             ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  What every importer returns, and its check.                     ║
# ╚══════════════════════════════════════════════════════════════════╝
"""One import in shared column names, before it is written to a project file.

Every importer returns an :class:`ImportBundle`; everything after that
(clean-up, report, project file) works on bundles only and never knows the
vendor.

Tables and columns (``source`` is the name of the file a row came from):

- ``animals``:     animal, collar_id (may be missing)
- ``fixes``:       animal, time, lat, lon, source
- ``cue_events``:  animal, time, kind, n_cues, fence_name, lat, lon, source
- ``fences``:      fence, name, version_time, source
- ``fence_rings``: fence, kind, ring_no, coordinates

``animal`` and ``fence`` are text ids. ``time`` and ``version_time`` are
timezone-aware UTC datetimes; ``lat`` and ``lon`` are floats (missing
allowed in cue events). ``kind`` uses :mod:`fencelens.model.vocabulary`.
``n_cues`` is how many cues of that kind the row stands for: 1 for vendors
that log every cue, more for vendors that log counts per interval.
``coordinates`` is a tuple of (lon, lat) pairs forming a closed ring;
``ring_no`` is 0 for the border and counts exclusion zones from 1.

``animals`` and ``fixes`` must not be empty. The other tables may be, for
vendors whose exports lack them (no fence polygons, no events).
"""

from __future__ import annotations

import dataclasses
import hashlib
import math
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from fencelens.constants import MAX_LATITUDE, MAX_LONGITUDE, MIN_RING_POINTS
from fencelens.model.report import Finding
from fencelens.model.vocabulary import CueKind, FenceKind

BUNDLE_COLUMNS: dict[str, tuple[str, ...]] = {
    "animals": ("animal", "collar_id"),
    "fixes": ("animal", "time", "lat", "lon", "source"),
    "cue_events": ("animal", "time", "kind", "n_cues", "fence_name", "lat", "lon", "source"),
    "fences": ("fence", "name", "version_time", "source"),
    "fence_rings": ("fence", "kind", "ring_no", "coordinates"),
}
TIME_COLUMNS: dict[str, str] = {"fixes": "time", "cue_events": "time", "fences": "version_time"}
FLOAT_COLUMNS: dict[str, tuple[str, ...]] = {"fixes": ("lat", "lon"), "cue_events": ("lat", "lon")}
TEXT_COLUMNS: dict[str, tuple[str, ...]] = {
    "animals": ("animal",),
    "fixes": ("animal",),
    "cue_events": ("animal",),
    "fences": ("fence", "name"),
    "fence_rings": ("fence",),
}
COUNT_COLUMNS: dict[str, tuple[str, ...]] = {"cue_events": ("n_cues",)}
REQUIRED_TABLES: tuple[str, ...] = ("animals", "fixes")
VOCABULARY_COLUMNS: dict[str, type] = {"cue_events": CueKind, "fence_rings": FenceKind}
HASH_CHUNK_BYTES = 1 << 20


@dataclass(frozen=True)
class SourceFile:
    """Identity of an imported file; the path itself is never stored."""

    name: str
    sha256: str
    size_bytes: int

    @classmethod
    def from_path(cls, path: Path) -> SourceFile:
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            while chunk := handle.read(HASH_CHUNK_BYTES):
                digest.update(chunk)
        return cls(path.name, digest.hexdigest(), path.stat().st_size)


@dataclass(frozen=True)
class ImportBundle:
    """The tables of one import; see the module docstring for the columns.

    ``findings`` are vendor-specific observations the importer wants in the
    report, e.g. names it merged.
    """

    source_files: tuple[SourceFile, ...]
    animals: pd.DataFrame
    fixes: pd.DataFrame
    cue_events: pd.DataFrame
    fences: pd.DataFrame
    fence_rings: pd.DataFrame
    findings: tuple[Finding, ...] = ()

    def table(self, name: str) -> pd.DataFrame:
        """The table called ``name`` (a key of ``BUNDLE_COLUMNS``)."""
        return getattr(self, name)

    def replace(self, **tables: pd.DataFrame) -> ImportBundle:
        """A copy with some tables replaced."""
        return dataclasses.replace(self, **tables)


def validate_bundle(bundle: ImportBundle) -> None:
    """Check shape, types, references and rings; an error here is an importer bug.

    Raises:
        ValueError: Naming the table and what is wrong with it.
    """
    validate_columns(bundle)
    validate_types(bundle)
    validate_counts(bundle)
    validate_references(bundle)
    validate_rings(bundle.fence_rings)


def validate_columns(bundle: ImportBundle) -> None:
    for name, columns in BUNDLE_COLUMNS.items():
        missing = set(columns) - set(bundle.table(name).columns)
        if missing:
            raise ValueError(f"bundle table {name!r} lacks columns {sorted(missing)}")


def validate_types(bundle: ImportBundle) -> None:
    """Times in UTC, floats, text ids and the shared vocabulary."""
    for name, column in TIME_COLUMNS.items():
        dtype = bundle.table(name)[column].dtype
        if not isinstance(dtype, pd.DatetimeTZDtype) or str(dtype.tz) != "UTC":
            raise ValueError(f"bundle table {name!r}: {column!r} is not in UTC")
    checks = (
        (FLOAT_COLUMNS, pd.api.types.is_float_dtype, "a float"),
        (TEXT_COLUMNS, pd.api.types.is_string_dtype, "a text"),
    )
    for columns_by_table, is_right_type, kind in checks:
        for name, columns in columns_by_table.items():
            wrong = [column for column in columns if not is_right_type(bundle.table(name)[column])]
            if wrong:
                raise ValueError(f"bundle table {name!r}: {wrong[0]!r} is not {kind} column")
    validate_vocabulary(bundle)


def validate_counts(bundle: ImportBundle) -> None:
    """Required tables have rows; count columns hold whole numbers of at least 1."""
    for name in REQUIRED_TABLES:
        if bundle.table(name).empty:
            raise ValueError(f"bundle table {name!r} is empty")
    for name, columns in COUNT_COLUMNS.items():
        for column in columns:
            values = bundle.table(name)[column]
            if not pd.api.types.is_integer_dtype(values) or (values < 1).any():
                raise ValueError(f"bundle table {name!r}: {column!r} must hold whole numbers ≥ 1")


def validate_vocabulary(bundle: ImportBundle) -> None:
    for name, vocabulary in VOCABULARY_COLUMNS.items():
        unknown = set(bundle.table(name)["kind"]) - {word.value for word in vocabulary}
        if unknown:
            raise ValueError(f"bundle table {name!r}: unknown kinds {sorted(unknown)}")


def validate_references(bundle: ImportBundle) -> None:
    """Every row points to a known animal, fence and source file; file names are unique."""
    names = [source.name for source in bundle.source_files]
    if len(set(names)) != len(names):
        raise ValueError(f"source files share a name: {sorted(names)}")
    expected = {
        ("fixes", "animal"): set(bundle.animals["animal"]),
        ("cue_events", "animal"): set(bundle.animals["animal"]),
        ("fence_rings", "fence"): set(bundle.fences["fence"]),
        ("fixes", "source"): set(names),
        ("cue_events", "source"): set(names),
        ("fences", "source"): set(names),
    }
    for (name, column), known in expected.items():
        unknown = set(bundle.table(name)[column]) - known
        if unknown:
            raise ValueError(f"bundle table {name!r}: unknown {column} {sorted(unknown)[:3]}")


def validate_rings(rings: pd.DataFrame) -> None:
    """Rings are closed, have at least ``MIN_RING_POINTS`` points and real coordinates."""
    for fence, kind, coordinates in rings[["fence", "kind", "coordinates"]].itertuples(index=False):
        where = f"ring {kind!r} of fence {fence!r}"
        if len(coordinates) < MIN_RING_POINTS:
            raise ValueError(f"{where} has {len(coordinates)} points")
        if not all(is_coordinate(lon, lat) for lon, lat in coordinates):
            raise ValueError(f"{where} has missing or impossible coordinates")
        if coordinates[0] != coordinates[-1]:
            raise ValueError(f"{where} is not closed")


def is_coordinate(lon: float, lat: float) -> bool:
    """True for finite values within ±180° longitude and ±90° latitude."""
    is_finite = math.isfinite(lon) and math.isfinite(lat)
    return is_finite and abs(lon) <= MAX_LONGITUDE and abs(lat) <= MAX_LATITUDE
