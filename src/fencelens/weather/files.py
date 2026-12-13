# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — weather.files                                       ║
# ║  « logger exports through a preset »                             ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Read, convert and join weather files; the                       ║
# ║  time step is inferred.                                          ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Weather from files (logger exports and other CSV) through a preset.

The time step is the most common step between rows. Columns the preset
does not map stay empty; values are converted to the shared units.
"""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path

import pandas as pd

from fencelens.constants import SECONDS_PER_MINUTE, WEATHER_UNITS
from fencelens.errors import ImportFormatError
from fencelens.model.series import SeriesBundle, SeriesSource, drop_repeated_times
from fencelens.parsing import (
    load_csv_text,
    parse_local_times,
    parse_numbers,
    parse_utc_times,
    validate_paths,
)
from fencelens.weather.file_preset import WeatherPreset
from fencelens.weather.units import convert

PROVIDER = "weather_file"
# A time step needs two rows.
MIN_ROWS = 2


def read_weather_files(paths: list[Path], preset: WeatherPreset) -> SeriesBundle:
    """Read one or more files of the same layout into one series.

    Raises:
        ImportFormatError: Naming the file, row and column of the first problem.
    """
    validate_paths(paths)
    tables = [load_weather_file(path, preset) for path in paths]
    table, conflicts = drop_repeated_times(pd.concat(tables, ignore_index=True))
    if len(table) < MIN_ROWS:
        names = ", ".join(path.name for path in paths)
        raise ImportFormatError(names, "needs at least two rows of weather")
    interval = infer_interval_minutes(table["time"])
    if preset.time_label == "start":
        table["time"] += pd.Timedelta(minutes=interval)
    source = SeriesSource(
        provider=PROVIDER,
        label=", ".join(sorted(path.name for path in paths)),
        interval_minutes=interval,
        licence=preset.licence,
        attribution=preset.attribution,
        request="weather preset: " + json.dumps(dataclasses.asdict(preset), ensure_ascii=False),
    )
    return SeriesBundle(source, table, (conflicts,))


def load_weather_file(path: Path, preset: WeatherPreset) -> pd.DataFrame:
    source = path.name
    frame = load_csv_text(path, sorted(set(preset.columns.values())))
    time_column = frame[preset.columns["time"]]
    if preset.time_zone is None:
        times = parse_utc_times(time_column, source, preset.time_format)
    else:
        times = parse_local_times(time_column, preset.local_times(), source)
    table = pd.DataFrame({"time": times})
    for variable, unit in WEATHER_UNITS.items():
        if variable in preset.columns:
            values = parse_numbers(frame[preset.columns[variable]], source)
            table[variable] = convert(values, variable, preset.units.get(variable, unit))
        else:
            table[variable] = float("nan")
    return table


def infer_interval_minutes(times: pd.Series) -> int:
    """The most common step between times, in whole minutes (at least 1)."""
    step = times.diff().dropna().mode().iloc[0]
    return max(1, round(step.total_seconds() / SECONDS_PER_MINUTE))
