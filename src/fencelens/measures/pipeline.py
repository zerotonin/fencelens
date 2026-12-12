# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — measures.pipeline                                   ║
# ║  « stored data in, measures out »                                ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Timeline, positions, escapes, daily table                       ║
# ║  and the report for one site.                                    ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Derive the fence timeline, escape episodes and daily table of one site.

Shared by the command line and the GUI; nothing is written here, the caller
stores the result with ``ProjectFile.store_derived``.
"""

from __future__ import annotations

import pandas as pd

from fencelens.errors import ProjectFileError
from fencelens.fences.geometry import LocalProjection
from fencelens.fences.positions import (
    build_shapes,
    find_contradicted_periods,
    find_escape_episodes,
    find_unusable_versions,
    place_fixes,
)
from fencelens.fences.timeline import build_fence_timeline
from fencelens.measures.daily import DailyInputs, build_daily_table
from fencelens.measures.weather import find_missing_variables, summarise_weather_days
from fencelens.model.derived import DerivedSite, SiteInputs
from fencelens.model.report import ImportReport, utc_now
from fencelens.model.vocabulary import FenceStatus

REPORT_SOURCE = "fencelens"


def run_derive(inputs: SiteInputs) -> DerivedSite:
    """Everything derived for one site, and the report on it.

    Raises:
        ProjectFileError: If the site has no positions.
    """
    fixes = inputs.fixes.dropna(subset=["lat", "lon"]).sort_values(
        ["animal_id", "time"], ignore_index=True
    )
    if fixes.empty:
        raise ProjectFileError(f"site {inputs.site.name!r} has no positions")
    period = (fixes["time"].min(), fixes["time"].max())
    timeline = build_fence_timeline(inputs.events, inputs.fences, period)
    # The positions' own centre: a stored centre far from them would scale distances.
    projection = LocalProjection(float(fixes["lat"].median()), float(fixes["lon"].median()))
    shapes = build_shapes(inputs.rings, projection)
    periods = timeline.periods
    with_shapes = periods.assign(
        shape=[None if pd.isna(fence) else shapes.get(int(fence)) for fence in periods["fence_id"]]
    )
    placed = place_fixes(fixes, with_shapes, projection)
    episodes = find_escape_episodes(placed)
    daily = build_daily_table(
        DailyInputs(
            placed=placed,
            events=inputs.events,
            episodes=episodes,
            weather_days=summarise_weather_days(
                inputs.weather, inputs.space_weather, inputs.site.time_zone
            ),
            zone=inputs.site.time_zone,
        )
    )
    findings = (
        *timeline.findings,
        find_unusable_versions(inputs.fences, shapes),
        find_contradicted_periods(placed, periods),
        find_missing_variables(inputs.weather, inputs.space_weather, period),
    )
    counts = count_rows(periods, episodes, daily)
    report = ImportReport(
        REPORT_SOURCE, utc_now(), counts, tuple(f for f in findings if f.count), kind="derived"
    )
    return DerivedSite(periods, episodes, daily, report)


def count_rows(
    periods: pd.DataFrame, episodes: pd.DataFrame, daily: pd.DataFrame
) -> dict[str, int]:
    """Row counts for the report: periods by status, episodes and animal days."""
    by_status = periods["status"].value_counts()
    return {
        "fence_periods": len(periods),
        **{f"periods_{status.value}": int(by_status.get(status, 0)) for status in FenceStatus},
        "escape_episodes": len(episodes),
        "animal_days": len(daily),
    }
