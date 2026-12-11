# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — weather.file_preset                                 ║
# ║  « any logger file, described in JSON »                          ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Columns, units, time zone and licence of                        ║
# ║  a weather file layout.                                          ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Presets for weather files (logger exports, CSV from any source), saved as JSON.

A preset names the file columns of the shared variables, their units if
they differ from the shared ones, how times are written, and where the
data come from::

    {
      "name": "Farm logger",
      "columns": {"time": "TIMESTAMP", "air_temp": "AirT_C_Avg", "rel_humidity": "RelHumid"},
      "units": {"sunshine": "h"},
      "time_zone": "Etc/GMT-1",
      "time_format": "%Y-%m-%d %H:%M:%S",
      "time_label": "end",
      "licence": "own measurements",
      "attribution": "Weather station of the farm"
    }

``time_zone`` and ``time_format`` follow the column-mapping rules of the
generic CSV importer. ``time_label`` says whether a time marks the ``end``
(default, as fencelens stores it) or the ``start`` of its interval.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from fencelens.constants import UNKNOWN_LICENCE, WEATHER_UNITS
from fencelens.errors import ImportFormatError
from fencelens.parsing import LocalTimes, validate_time_settings
from fencelens.weather.units import UNIT_CONVERSIONS

KEYS = {
    "name",
    "columns",
    "units",
    "time_zone",
    "time_format",
    "time_label",
    "licence",
    "attribution",
}
TIME_LABELS = ("end", "start")


@dataclass(frozen=True)
class WeatherPreset:
    """How to read one kind of weather file."""

    name: str
    columns: dict[str, str]
    units: dict[str, str] = field(default_factory=dict)
    time_zone: str | None = None
    time_format: str | None = None
    time_label: str = TIME_LABELS[0]
    licence: str = UNKNOWN_LICENCE
    attribution: str = ""

    def local_times(self) -> LocalTimes:
        return LocalTimes(str(self.time_zone), self.time_format)


def load_weather_preset(path: Path) -> WeatherPreset:
    """Read and check a JSON weather preset.

    Raises:
        ImportFormatError: Naming the preset file and what is wrong in it.
    """
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ImportFormatError(path.name, f"cannot read the weather preset ({error})") from None
    try:
        return parse_weather_preset(data)
    except ValueError as error:
        raise ImportFormatError(path.name, str(error)) from None


def parse_weather_preset(data: object) -> WeatherPreset:
    """Build a preset from parsed JSON.

    Raises:
        ValueError: Naming the key that is missing or wrong.
    """
    if not isinstance(data, dict):
        raise ValueError("a weather preset is a JSON object")
    unknown = set(data) - KEYS
    if unknown:
        raise ValueError(f"unknown keys {sorted(unknown)}; expected {sorted(KEYS)}")
    columns = text_values(data.get("columns"), "columns")
    validate_columns(columns)
    units = text_values(data.get("units", {}), "units")
    validate_units(units, columns)
    texts = {
        key: data.get(key)
        for key in ("name", "time_zone", "time_format", "time_label", "licence", "attribution")
    }
    bad = [key for key, value in texts.items() if value is not None and not isinstance(value, str)]
    if bad:
        raise ValueError(f"{bad[0]!r} must be text in quotes")
    validate_time_settings(texts["time_zone"], texts["time_format"])
    if texts["time_label"] not in (None, *TIME_LABELS):
        raise ValueError(f"'time_label' must be one of {list(TIME_LABELS)}")
    return WeatherPreset(
        name=texts["name"] or "",
        columns=columns,
        units=units,
        time_zone=texts["time_zone"],
        time_format=texts["time_format"],
        time_label=texts["time_label"] or TIME_LABELS[0],
        licence=texts["licence"] or UNKNOWN_LICENCE,
        attribution=texts["attribution"] or "",
    )


def text_values(value: object, key: str) -> dict[str, str]:
    if not isinstance(value, dict):
        raise ValueError(f"{key!r} must be an object")
    bad = [name for name, text in value.items() if not isinstance(text, str) or not text.strip()]
    if bad:
        raise ValueError(f"{key!r}: {bad[0]!r} must be text in quotes")
    return dict(value)


def validate_columns(columns: dict[str, str]) -> None:
    if "time" not in columns:
        raise ValueError("'columns' needs 'time'")
    unknown = set(columns) - {"time", *WEATHER_UNITS}
    if unknown:
        raise ValueError(
            f"'columns' has unknown variables {sorted(unknown)}; known: {list(WEATHER_UNITS)}"
        )
    if set(columns) == {"time"}:
        raise ValueError("'columns' needs at least one weather variable")


def validate_units(units: dict[str, str], columns: dict[str, str]) -> None:
    for variable, unit in units.items():
        if variable not in UNIT_CONVERSIONS:
            raise ValueError(f"'units' names {variable!r}, which has no unit")
        if variable not in columns:
            raise ValueError(f"'units' names {variable!r}, which 'columns' does not map")
        known = list(UNIT_CONVERSIONS[variable])
        if unit not in known:
            raise ValueError(f"unit {unit!r} of {variable!r} is unknown; known: {known}")
