# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — importers.mapping                                   ║
# ║  « your columns, our names »                                     ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  JSON presets for the generic CSV importer.                      ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Column mappings for the generic CSV importer, saved as JSON presets.

A preset names the file columns that hold each shared column::

    {
      "name": "Farm logger",
      "fixes": {
        "columns": {"animal": "Tier", "time": "Zeit", "lat": "Breite", "lon": "Länge"},
        "time_zone": "Europe/Berlin",
        "time_format": "%d.%m.%Y %H:%M:%S"
      },
      "cue_events": {
        "columns": {"animal": "Tier", "time": "Zeit", "kind": "Signal"},
        "time_zone": "Europe/Berlin",
        "time_format": "%d.%m.%Y %H:%M:%S",
        "words": {"Ton": "sound", "Strom": "pulse"}
      }
    }

``time_zone`` is given only when times are written without an offset;
``time_format`` only when they are not ISO 8601 (with ``%z`` for an offset
when there is no ``time_zone``). ``cue_events`` is optional.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fencelens.errors import ImportFormatError
from fencelens.importers.parsing import LocalTimes
from fencelens.model.vocabulary import CueKind

REQUIRED_COLUMNS = {
    "fixes": ("animal", "time", "lat", "lon"),
    "cue_events": ("animal", "time", "kind"),
}
OPTIONAL_COLUMNS = {
    "fixes": ("collar_id",),
    "cue_events": ("n_cues", "fence_name", "lat", "lon"),
}
TOP_KEYS = {"name", "fixes", "cue_events"}
TABLE_KEYS = {
    "fixes": {"columns", "time_zone", "time_format"},
    "cue_events": {"columns", "time_zone", "time_format", "words"},
}


@dataclass(frozen=True)
class TableMapping:
    """File columns of one shared table.

    Attributes:
        columns:     Shared column name → column name in the file.
        time_zone:   Zone of times written without an offset; None if they carry one.
        time_format: ``strptime`` format; None for ISO 8601.
        words:       Vendor cue word → shared cue kind (cue events only).
    """

    columns: dict[str, str]
    time_zone: str | None = None
    time_format: str | None = None
    words: dict[str, str] = field(default_factory=dict)

    def local_times(self) -> LocalTimes:
        """How to read local times (only when ``time_zone`` is set)."""
        return LocalTimes(str(self.time_zone), self.time_format)


@dataclass(frozen=True)
class ColumnMapping:
    """A saved preset: positions and, optionally, cue events."""

    name: str
    fixes: TableMapping
    cue_events: TableMapping | None = None


def load_mapping(path: Path) -> ColumnMapping:
    """Read and check a JSON preset.

    Raises:
        ImportFormatError: Naming the preset file and what is wrong in it.
    """
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ImportFormatError(path.name, f"cannot read the column mapping ({error})") from None
    try:
        return parse_mapping(data)
    except ValueError as error:
        raise ImportFormatError(path.name, str(error)) from None


def parse_mapping(data: object) -> ColumnMapping:
    """Build a mapping from parsed JSON.

    Raises:
        ValueError: Naming the key that is missing or wrong.
    """
    if not isinstance(data, dict) or "fixes" not in data:
        raise ValueError("a column mapping needs a 'fixes' section")
    unknown = set(data) - TOP_KEYS
    if unknown:
        raise ValueError(f"unknown keys {sorted(unknown)}; expected {sorted(TOP_KEYS)}")
    events = data.get("cue_events")
    return ColumnMapping(
        name=str(data.get("name", "")),
        fixes=parse_table(data["fixes"], "fixes"),
        cue_events=None if events is None else parse_table(events, "cue_events"),
    )


def parse_table(section: object, table: str) -> TableMapping:
    if not isinstance(section, dict):
        raise ValueError(f"section {table!r} must be an object")
    unknown_keys = set(section) - TABLE_KEYS[table]
    if unknown_keys:
        raise ValueError(f"section {table!r} has unknown keys {sorted(unknown_keys)}")
    columns = text_mapping(section.get("columns"), f"{table}.columns")
    validate_columns(columns, table)
    words = text_mapping(section.get("words", {}), f"{table}.words")
    validate_words(words, table)
    time_zone = optional_text(section, "time_zone", table)
    time_format = optional_text(section, "time_format", table)
    validate_times(time_zone, time_format, table)
    return TableMapping(columns, time_zone, time_format, words)


def text_mapping(value: object, where: str) -> dict[str, str]:
    """A JSON object whose values are all non-empty text."""
    if not isinstance(value, dict):
        raise ValueError(f"{where!r} must be an object")
    bad = [key for key, text in value.items() if not isinstance(text, str) or not text.strip()]
    if bad:
        raise ValueError(f"{where!r}: {bad[0]!r} must be a column name or word in quotes")
    return dict(value)


def optional_text(section: dict, key: str, table: str) -> str | None:
    value = section.get(key)
    if value is not None and not isinstance(value, str):
        raise ValueError(f"section {table!r}: {key!r} must be text in quotes")
    return value


def validate_columns(columns: dict[str, str], table: str) -> None:
    missing = set(REQUIRED_COLUMNS[table]) - set(columns)
    if missing:
        raise ValueError(f"section {table!r} lacks columns for {sorted(missing)}")
    unknown = set(columns) - {*REQUIRED_COLUMNS[table], *OPTIONAL_COLUMNS[table]}
    if unknown:
        raise ValueError(f"section {table!r} maps unknown columns {sorted(unknown)}")


def validate_words(words: dict[str, str], table: str) -> None:
    if table == "cue_events" and not words:
        raise ValueError("section 'cue_events' needs 'words' for the cue kinds")
    unknown = set(words.values()) - {kind.value for kind in CueKind}
    if unknown:
        expected = [kind.value for kind in CueKind]
        raise ValueError(f"unknown cue kinds {sorted(unknown)}; expected {expected}")


def validate_times(time_zone: str | None, time_format: str | None, table: str) -> None:
    """A format needs ``%z`` exactly when times carry an offset (no ``time_zone``)."""
    has_offset = time_format is not None and "%z" in time_format
    if time_zone is None:
        if time_format is not None and not has_offset:
            raise ValueError(
                f"section {table!r}: 'time_format' without %z needs a 'time_zone' "
                "(times without an offset are local times)"
            )
        return
    if has_offset:
        raise ValueError(f"section {table!r}: a 'time_format' with %z needs no 'time_zone'")
    try:
        ZoneInfo(time_zone)
    except (ZoneInfoNotFoundError, ValueError):
        raise ValueError(f"section {table!r}: unknown time zone {time_zone!r}") from None
