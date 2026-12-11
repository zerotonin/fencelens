# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — model.series_checks                                 ║
# ║  « same checks for every provider »                              ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Impossible values cleared, gaps, empty variables,               ║
# ║  uncovered period and far stations reported.                     ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Checks every weather and space-weather series gets, whatever the provider.

Values that cannot be true are cleared (the row stays) and counted. Gaps,
variables without any value, parts of the study period the series does
not cover, and a far station are reported; nothing is filled in.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from fencelens.constants import (
    FAR_STATION_KM,
    N_REPORT_EXAMPLES,
    SERIES_GAP_FACTOR,
    SPACE_WEATHER_LIMITS,
    WEATHER_LIMITS,
)
from fencelens.model.report import Finding, ImportReport, utc_now
from fencelens.model.series import (
    SPACE_WEATHER_COLUMNS,
    WEATHER_COLUMNS,
    Period,
    SeriesBundle,
    SeriesImport,
    validate_series,
)

HOURS_PER_SECOND = 1 / 3600


def prepare_weather(bundle: SeriesBundle, period: Period) -> SeriesImport:
    """Validate, clear impossible values and report a weather series for one site."""
    validate_series(bundle, WEATHER_COLUMNS)
    minutes = bundle.source.interval_minutes
    limits = {**WEATHER_LIMITS, "sunshine": (0.0, float(minutes))}
    return prepare(bundle, limits, period)


def prepare_space_weather(bundle: SeriesBundle, period: Period) -> SeriesImport:
    """Validate, clear impossible values and report a space-weather series."""
    validate_series(bundle, SPACE_WEATHER_COLUMNS)
    return prepare(bundle, SPACE_WEATHER_LIMITS, period)


def prepare(
    bundle: SeriesBundle, limits: dict[str, tuple[float, float]], period: Period
) -> SeriesImport:
    table, cleared = clear_impossible_values(bundle.table, limits)
    minutes = bundle.source.interval_minutes
    findings = [
        cleared,
        *bundle.findings,
        find_far_station(bundle.source.distance_km),
        find_empty_variables(table),
        find_series_gaps(table, minutes),
        find_uncovered_period(table, period, minutes),
    ]
    variables = table.columns[1:]
    row_counts = {"series_rows": len(table)} | {
        name: int(table[name].notna().sum()) for name in variables
    }
    kept = tuple(finding for finding in findings if finding.count)
    report = ImportReport(bundle.source.label, utc_now(), row_counts, kept)
    return SeriesImport(SeriesBundle(bundle.source, table, bundle.findings), report)


def clear_impossible_values(
    table: pd.DataFrame, limits: dict[str, tuple[float, float]]
) -> tuple[pd.DataFrame, Finding]:
    """Clear values outside ``limits``; one example per affected variable."""
    cleaned = table.copy()
    examples = []
    total = 0
    for name, (low, high) in limits.items():
        is_bad = ~cleaned[name].between(low, high) & cleaned[name].notna()
        if is_bad.any():
            total += int(is_bad.sum())
            examples.append({"variable": name, "values": int(is_bad.sum())})
            cleaned.loc[is_bad, name] = np.nan
    examples = examples[:N_REPORT_EXAMPLES]
    return cleaned, Finding("impossible_values", total, tuple(examples), is_removal=True)


def find_far_station(distance_km: float | None) -> Finding:
    if distance_km is None or distance_km <= FAR_STATION_KM:
        return Finding("far_station", 0)
    return Finding(
        "far_station", 1, params={"km": FAR_STATION_KM, "distance": round(distance_km, 1)}
    )


def find_empty_variables(table: pd.DataFrame) -> Finding:
    """Variables without a single value."""
    empty = [name for name in table.columns[1:] if table[name].isna().all()]
    return Finding("empty_variables", len(empty), tuple({"variable": name} for name in empty))


def find_series_gaps(table: pd.DataFrame, interval_minutes: int) -> Finding:
    """Per variable, steps between values longer than ``SERIES_GAP_FACTOR`` intervals."""
    limit = pd.Timedelta(minutes=SERIES_GAP_FACTOR * interval_minutes)
    gaps = []
    for variable in table.columns[1:]:
        times = table.loc[table[variable].notna(), "time"].reset_index(drop=True)
        step = times.diff()
        gaps += [(step[i], variable, times[i]) for i in step.index[step > limit]]
    gaps.sort(key=lambda gap: gap[0], reverse=True)
    examples = tuple(
        {
            "variable": variable,
            "start_at": format_utc(end - length),
            "end_at": format_utc(end),
            "hours": round(length.total_seconds() * HOURS_PER_SECOND, 1),
        }
        for length, variable, end in gaps[:N_REPORT_EXAMPLES]
    )
    params = {"minutes": SERIES_GAP_FACTOR * interval_minutes}
    return Finding("series_gaps", len(gaps), examples, params)


def find_uncovered_period(table: pd.DataFrame, period: Period, interval_minutes: int) -> Finding:
    """Per variable with values, parts of ``period`` before its first or after its last value.

    Variables without any value are left to ``empty_variables``; a series
    without any value at all is uncovered for the whole period.
    """
    start, end = period
    if table.iloc[:, 1:].isna().all().all():
        example = {"variable": "all", "start_at": format_utc(start), "end_at": format_utc(end)}
        return Finding("uncovered_period", 1, (example,))
    limit = pd.Timedelta(minutes=SERIES_GAP_FACTOR * interval_minutes)
    examples = []
    for variable in table.columns[1:]:
        times = table.loc[table[variable].notna(), "time"]
        if times.empty:
            continue
        for begin, finish in ((start, times.min()), (times.max(), end)):
            if finish - begin > limit:
                examples.append(
                    {
                        "variable": variable,
                        "start_at": format_utc(begin),
                        "end_at": format_utc(finish),
                    }
                )
    return Finding("uncovered_period", len(examples), tuple(examples[:N_REPORT_EXAMPLES]))


def format_utc(time: pd.Timestamp) -> str:
    return time.tz_convert("UTC").isoformat(timespec="milliseconds")
