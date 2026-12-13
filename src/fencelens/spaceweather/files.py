# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — spaceweather.files                                  ║
# ║  « offline indices »                                             ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Saved GFZ JSON files or a plain CSV.                            ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Space weather from files, for offline work.

Two layouts:

- GFZ JSON files as the web service returns them, one per index (Hp30,
  ap30, Kp), for example saved from a browser or another project;
- a CSV with the columns ``time`` (ISO 8601 with offset), ``hp30`` and,
  if known, ``ap30`` and ``kp``.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from fencelens.constants import UNKNOWN_LICENCE
from fencelens.errors import ImportFormatError
from fencelens.model.series import (
    SPACE_WEATHER_COLUMNS,
    SeriesBundle,
    SeriesSource,
    drop_repeated_times,
)
from fencelens.parsing import (
    load_csv_text,
    load_header,
    parse_numbers,
    parse_utc_times,
    validate_paths,
)
from fencelens.spaceweather.gfz_format import (
    ATTRIBUTION,
    INDICES,
    INTERVAL_MINUTES,
    LICENCE,
    build_table,
    parse_index,
)

PROVIDER = "space_weather_file"


def read_space_weather_files(paths: list[Path]) -> SeriesBundle:
    """Read GFZ JSON files (all three indices) or one CSV.

    Raises:
        ImportFormatError: Naming the file and what it lacks.
    """
    validate_paths(paths)
    if len(paths) == 1 and paths[0].suffix.lower() == ".csv":
        source = file_source(paths, INTERVAL_MINUTES)
        source = SeriesSource(source.provider, source.label, INTERVAL_MINUTES, UNKNOWN_LICENCE, "")
        table, conflicts = drop_repeated_times(load_csv(paths[0]))
        return SeriesBundle(source, table, (conflicts,))
    indices = {}
    for path in paths:
        payload = load_json(path)
        found = [index for index in INDICES if index in payload]
        if not found or "datetime" not in payload:
            raise ImportFormatError(path.name, f"not a GFZ index file (expected one of {INDICES})")
        try:
            indices[found[0]] = parse_index(payload, found[0])
        except (ValueError, TypeError) as error:
            raise ImportFormatError(path.name, f"cannot be read ({error})") from None
    missing = [index for index in INDICES if index not in indices]
    if missing:
        names = ", ".join(path.name for path in paths)
        raise ImportFormatError(names, f"GFZ files for {missing} are missing")
    return SeriesBundle(file_source(paths, INTERVAL_MINUTES), build_table(indices))


def load_json(path: Path) -> dict:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ImportFormatError(path.name, f"cannot be read as JSON ({error})") from None
    if not isinstance(payload, dict):
        raise ImportFormatError(path.name, "is not a GFZ index file")
    return payload


def load_csv(path: Path) -> pd.DataFrame:
    """A space-weather CSV; ``ap30`` and ``kp`` may be missing."""
    header = set(load_header(path))
    if not {"time", "hp30"} <= header:
        raise ImportFormatError(path.name, "needs the columns 'time' and 'hp30'")
    present = [column for column in SPACE_WEATHER_COLUMNS if column in header]
    frame = load_csv_text(path, present)
    table = pd.DataFrame({"time": parse_utc_times(frame["time"], path.name)})
    for column in SPACE_WEATHER_COLUMNS[1:]:
        values = frame[column] if column in frame else pd.Series("", index=frame.index)
        table[column] = parse_numbers(values.rename(column), path.name)
    return table


def file_source(paths: list[Path], interval_minutes: int) -> SeriesSource:
    """A file source; GFZ files keep the GFZ licence and attribution."""
    return SeriesSource(
        provider=PROVIDER,
        label=", ".join(sorted(path.name for path in paths)),
        interval_minutes=interval_minutes,
        licence=LICENCE,
        attribution=ATTRIBUTION,
    )
