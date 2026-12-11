# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — importers.monil                                     ║
# ║  « three files per site »                                        ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  GNSS, events and fences of a Monil export.                      ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Monil virtual-fencing exports: one GNSS, one events and one fences file per site.

Quirks handled here and nowhere else:

- Animals are identified by ``short_id``, text with leading zeros (``002889``);
  rows without it are refused, as fencelens cannot tell whose they are.
- ``epulse`` is Monil's word for the electric pulse.
- Fence names can end in a space; it is removed, which can merge two names
  (reported).
- A fence version (``fence_id``) holds one ``border`` ring and up to two
  ``exclusion_zone_<n>`` rings; ``point_seq`` restarts for each ring.

Column maps go from shared names to Monil's names, so error messages quote
the columns as they appear in the file.
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

from fencelens.errors import ImportFormatError
from fencelens.importers.assemble import build_animals, build_rings
from fencelens.importers.parsing import (
    fail_at_first,
    load_csv_text,
    load_header,
    map_words,
    parse_numbers,
    parse_utc_times,
    require_values,
)
from fencelens.model.bundle import ImportBundle, SourceFile
from fencelens.model.report import Finding
from fencelens.model.vocabulary import CueKind, FenceKind

GNSS = {
    "time": "time",
    "animal": "short_id",
    "collar_id": "device_id",
    "lat": "last_latitude_deg",
    "lon": "last_longitude_deg",
}
EVENTS = {
    "animal": "Short ID",
    "time": "Time",
    "kind": "Event Type",
    "fence_name": "Fence Name",
    "lat": "Latitude (deg)",
    "lon": "Longitude (deg)",
}
FENCES = {
    "fence": "fence_id",
    "name": "name",
    "ring_type": "type",
    "point_seq": "point_seq",
    "lon": "longitude",
    "lat": "latitude",
    "version_time": "timestamp",
}
FILE_KINDS = {"gnss": GNSS, "events": EVENTS, "fences": FENCES}
CUE_WORDS = {"sound": CueKind.SOUND, "epulse": CueKind.PULSE, "escape": CueKind.ESCAPE}
BORDER_WORD = "border"
EXCLUSION_WORD = re.compile(r"^exclusion_zone_(\d+)$")


class MonilImporter:
    """Reads the three CSV files of one Monil site export."""

    name = "monil"

    def detect(self, paths: list[Path]) -> float:
        """Share of ``paths`` whose header is a Monil GNSS, events or fences header."""
        if not paths:
            return 0.0
        return sum(classify_file(path) is not None for path in paths) / len(paths)

    def read(self, paths: list[Path]) -> ImportBundle:
        """Read one site's GNSS, events and fences files."""
        files = assign_files(paths)
        fixes = load_gnss(files["gnss"])
        events = load_events(files["events"])
        fences, points = load_fences(files["fences"])
        return ImportBundle(
            source_files=tuple(SourceFile.from_path(path) for path in files.values()),
            animals=build_animals(fixes, events),
            fixes=fixes.drop(columns="collar_id"),
            cue_events=events,
            fences=fences.drop(columns="raw_name").drop_duplicates("fence", ignore_index=True),
            fence_rings=build_rings(points, files["fences"].name),
            findings=find_merged_fence_names(fences),
        )


def classify_file(path: Path) -> str | None:
    """``gnss``, ``events`` or ``fences`` if the header matches, else None."""
    try:
        header = set(load_header(path))
    except ImportFormatError:
        return None
    return next(
        (kind for kind, columns in FILE_KINDS.items() if set(columns.values()) <= header), None
    )


def assign_files(paths: list[Path]) -> dict[str, Path]:
    """Exactly one file of each kind.

    Raises:
        ImportFormatError: If a file is not recognised, a kind is missing or appears twice.
    """
    files: dict[str, Path] = {}
    for path in paths:
        kind = classify_file(path)
        if kind is None:
            raise ImportFormatError(path.name, explain_unknown_file(path))
        if kind in files:
            raise ImportFormatError(path.name, f"second {kind} file next to {files[kind].name}")
        files[kind] = path
    missing = set(FILE_KINDS) - set(files)
    if missing:
        names = ", ".join(path.name for path in paths)
        raise ImportFormatError(names, f"Monil export lacks the {', '.join(sorted(missing))} file")
    return files


def explain_unknown_file(path: Path) -> str:
    """Name the Monil file kind ``path`` resembles most and the columns it lacks.

    Raises:
        ImportFormatError: If the file cannot be read at all.
    """
    header = set(load_header(path))
    kind, columns = max(FILE_KINDS.items(), key=lambda item: len(header & set(item[1].values())))
    if not header & set(columns.values()):
        return "not a Monil GNSS, events or fences file"
    missing = sorted(set(columns.values()) - header)
    return f"not a Monil file; as a {kind} file it lacks the columns {missing}"


def parse_positions(
    frame: pd.DataFrame, columns: dict[str, str], source: str
) -> dict[str, pd.Series]:
    """``time``, ``lat`` and ``lon`` columns parsed from their vendor columns."""
    return {
        "time": parse_utc_times(frame[columns["time"]], source),
        "lat": parse_numbers(frame[columns["lat"]], source),
        "lon": parse_numbers(frame[columns["lon"]], source),
    }


def load_gnss(path: Path) -> pd.DataFrame:
    frame = load_csv_text(path, list(GNSS.values()))
    for shared in ("animal", "collar_id"):
        require_values(frame[GNSS[shared]], path.name)
    return pd.DataFrame(
        {
            "animal": frame[GNSS["animal"]].str.strip(),
            "collar_id": frame[GNSS["collar_id"]].str.strip(),
            **parse_positions(frame, GNSS, path.name),
            "source": path.name,
        }
    )


def load_events(path: Path) -> pd.DataFrame:
    frame = load_csv_text(path, list(EVENTS.values()))
    require_values(frame[EVENTS["animal"]], path.name)
    positions = parse_positions(frame, EVENTS, path.name)
    return pd.DataFrame(
        {
            "animal": frame[EVENTS["animal"]].str.strip(),
            "time": positions["time"],
            "kind": map_words(frame[EVENTS["kind"]], CUE_WORDS, path.name),
            "fence_name": frame[EVENTS["fence_name"]].str.strip(),
            "lat": positions["lat"],
            "lon": positions["lon"],
            "source": path.name,
        }
    )


def load_fences(path: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Fence versions (one row per corner, with the raw name) and ring corners."""
    source = path.name
    frame = load_csv_text(path, list(FENCES.values()))
    for shared in ("fence", "ring_type", "point_seq", "lon", "lat"):
        require_values(frame[FENCES[shared]], source)
    kinds = parse_ring_types(frame[FENCES["ring_type"]], source)
    corners = pd.DataFrame(
        {
            "fence": frame[FENCES["fence"]].str.strip(),
            "raw_name": frame[FENCES["name"]],
            "name": frame[FENCES["name"]].str.strip(),
            "version_time": parse_utc_times(frame[FENCES["version_time"]], source),
            "kind": kinds["kind"],
            "ring_no": kinds["ring_no"],
            "point_seq": parse_numbers(frame[FENCES["point_seq"]], source),
            "lon": parse_numbers(frame[FENCES["lon"]], source),
            "lat": parse_numbers(frame[FENCES["lat"]], source),
        }
    )
    validate_one_version_per_fence(corners, source)
    fences = corners[["fence", "name", "raw_name", "version_time"]].assign(source=source)
    return fences, corners[["fence", "kind", "ring_no", "point_seq", "lon", "lat"]]


def parse_ring_types(words: pd.Series, source: str) -> pd.DataFrame:
    """``border`` → (border, 0); ``exclusion_zone_2`` → (exclusion, 2), row by row."""
    stripped = words.str.strip()
    lookup = {word: parse_ring_type(word) for word in stripped.unique()}
    is_unknown = stripped.map(lambda word: lookup[word] is None).astype(bool)
    fail_at_first(words[is_unknown], source, "unknown fence type {value} in {column}")
    return pd.DataFrame(
        {
            "kind": stripped.map(lambda w: lookup[w][0]),
            "ring_no": stripped.map(lambda w: lookup[w][1]),
        }
    )


def parse_ring_type(word: str) -> tuple[str, int] | None:
    if word == BORDER_WORD:
        return FenceKind.BORDER.value, 0
    match = EXCLUSION_WORD.match(word)
    return (FenceKind.EXCLUSION.value, int(match.group(1))) if match else None


def validate_one_version_per_fence(corners: pd.DataFrame, source: str) -> None:
    counts = corners.groupby("fence")[["name", "version_time"]].nunique()
    ambiguous = counts[(counts > 1).any(axis=1)]
    if not ambiguous.empty:
        raise ImportFormatError(
            source, f"fence_id {ambiguous.index[0]} has several names or timestamps"
        )


def find_merged_fence_names(fences: pd.DataFrame) -> tuple[Finding, ...]:
    """Names that differed only by surrounding spaces and were merged."""
    variants = fences.drop_duplicates(["name", "raw_name"]).groupby("name")["raw_name"].nunique()
    merged = variants[variants > 1]
    examples = tuple({"name": name, "variants": int(count)} for name, count in merged.items())
    return (Finding("merged_fence_names", len(merged), examples),) if len(merged) else ()
