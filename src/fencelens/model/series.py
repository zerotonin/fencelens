# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — model.series                                        ║
# ║  « weather in, same shape for every provider »                   ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Source metadata, the series bundle and                          ║
# ║  the hand-over check for providers.                              ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Weather and space-weather series as handed over by their providers.

A provider returns a :class:`SeriesBundle`: where the values come from
(:class:`SeriesSource`) and one table with ``time`` (UTC, sorted, unique)
and one float column per variable, in the units of ``WEATHER_UNITS``.
Missing values are NaN; nothing is filled in.

Time labels differ by kind, each as its main source publishes it:

- **Weather:** ``time`` is the *end* of the interval for sums and means
  (precipitation, radiation, sunshine; DWD and Open-Meteo do this), and the
  moment of measurement for instantaneous values. A service that labels
  the interval start must be shifted by one step.
- **Space weather:** ``time`` is the *start* of the index interval (Hp30
  and ap30 for 30 min, Kp for 3 h), as GFZ publishes it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TypeAlias

import pandas as pd

from fencelens.constants import N_REPORT_EXAMPLES, WEATHER_UNITS
from fencelens.model.report import Finding, ImportReport

Period: TypeAlias = tuple[pd.Timestamp, pd.Timestamp]
WEATHER_COLUMNS: tuple[str, ...] = ("time", *WEATHER_UNITS)
SPACE_WEATHER_COLUMNS: tuple[str, ...] = ("time", "hp30", "ap30", "kp")


@dataclass(frozen=True)
class SeriesSource:
    """Where a series comes from; stored with it, shown in every report.

    Attributes:
        provider:         Provider name, e.g. ``dwd``, ``open_meteo``, ``gfz``.
        label:            Unique within a site, e.g. ``DWD 00433 Berlin-Tempelhof``.
        interval_minutes: Time step of the series.
        licence:          Licence of the data, e.g. ``CC BY 4.0``.
        attribution:      Text the provider asks to be shown.
        request:          What was sent to fetch it ("" for files).
        station_id:       Station of station data.
        position:         (lat, lon) of the station or grid cell (public data).
        distance_km:      Distance from the site centre to ``position``.
    """

    provider: str
    label: str
    interval_minutes: int
    licence: str
    attribution: str
    request: str = ""
    station_id: str | None = None
    position: tuple[float, float] | None = None
    distance_km: float | None = None


@dataclass(frozen=True)
class SeriesBundle:
    """A series and its source; ``table`` has the columns of its kind.

    ``findings`` are what only the provider can tell, e.g. a nearer station
    that has a variable this one lacks.
    """

    source: SeriesSource
    table: pd.DataFrame
    findings: tuple[Finding, ...] = ()


@dataclass(frozen=True)
class SeriesImport:
    """A checked series and its report, ready to be stored."""

    bundle: SeriesBundle
    report: ImportReport


def validate_series(bundle: SeriesBundle, columns: tuple[str, ...]) -> None:
    """Check a bundle before it is written.

    Raises:
        ValueError: Naming the problem; the provider has a bug.
    """
    table = bundle.table
    if tuple(table.columns) != columns:
        raise ValueError(f"series columns {list(table.columns)}, expected {list(columns)}")
    if not isinstance(table["time"].dtype, pd.DatetimeTZDtype) or str(table["time"].dt.tz) != "UTC":
        raise ValueError("series 'time' must hold UTC datetimes")
    if not table["time"].is_monotonic_increasing or table["time"].duplicated().any():
        raise ValueError("series times must be sorted and unique")
    for column in columns[1:]:
        if not pd.api.types.is_float_dtype(table[column]):
            raise ValueError(f"series column {column!r} must hold floats")
    if bundle.source.interval_minutes <= 0:
        raise ValueError("series interval must be positive")


def pad_to_days(period: Period) -> Period:
    """``period`` widened to whole UTC days (the last day included)."""
    return period[0].floor("D"), period[1].floor("D") + pd.Timedelta(days=1)


def drop_repeated_times(table: pd.DataFrame) -> tuple[pd.DataFrame, Finding]:
    """Keep the first row per time, sorted; report times repeated with other values."""
    is_conflict = table.duplicated("time", keep=False) & ~table.duplicated(keep=False)
    conflicts = table.loc[is_conflict, "time"].drop_duplicates().sort_values()
    examples = tuple(
        {"time_at": time.isoformat(timespec="milliseconds")}
        for time in conflicts.head(N_REPORT_EXAMPLES)
    )
    kept = table.drop_duplicates("time").sort_values("time", ignore_index=True)
    return kept, Finding("conflicting_times", len(conflicts), examples)
