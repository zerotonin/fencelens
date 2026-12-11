# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — importers.cleanup                                   ║
# ║  « remove the impossible, report the odd »                       ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Vendor-neutral checks after every import.                       ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Clean-up and checks that run after every importer, whatever the vendor.

Only rows that cannot be true are removed: fixes with impossible
coordinates, repeated fixes of one animal at one time, and repeated cue
events of one animal, time and kind (a repeat with another count is
reported as a conflict). Cue events with impossible coordinates are kept
without coordinates. Everything else that looks odd is reported and
kept: the user decides, with the report in hand.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from fencelens.constants import (
    FAR_FROM_SITE_KM,
    MAX_CUES_PER_ROW,
    MAX_FIX_GAP_MINUTES,
    MAX_LATITUDE,
    MAX_LONGITUDE,
    MIN_FIXES_PER_ANIMAL,
    N_REPORT_EXAMPLES,
)
from fencelens.geo import compute_distance_km
from fencelens.model.bundle import ImportBundle
from fencelens.model.report import Finding
from fencelens.model.vocabulary import FenceKind

HOURS_PER_SECOND = 1 / 3600


@dataclass(frozen=True)
class CleanResult:
    """The cleaned bundle, what was found, and the site centre (lat, lon)."""

    bundle: ImportBundle
    findings: tuple[Finding, ...]
    centre: tuple[float, float] | None


def clean_bundle(bundle: ImportBundle) -> CleanResult:
    """Sort, remove impossible rows and collect findings for the report."""
    fixes, fix_removals = drop_impossible_fixes(sort_by_animal_time(bundle.fixes))
    events, event_removals = clean_cue_events(sort_by_animal_time(bundle.cue_events))
    centre = compute_site_centre(bundle.fence_rings, fixes)
    findings = [
        *fix_removals,
        *event_removals,
        *bundle.findings,
        *find_high_cue_counts(events),
        *find_fix_gaps(fixes),
        *find_sparse_animals(fixes, bundle.animals),
        *find_fixes_far_from_site(fixes, centre),
        *find_unknown_fence_names(events, bundle.fences),
        *find_reused_fence_names(bundle.fences),
    ]
    cleaned = bundle.replace(fixes=fixes, cue_events=events)
    return CleanResult(cleaned, tuple(finding for finding in findings if finding.count), centre)


def sort_by_animal_time(frame: pd.DataFrame) -> pd.DataFrame:
    return frame.sort_values(["animal", "time"], kind="stable", ignore_index=True)


def format_utc(time: pd.Timestamp) -> str:
    """A timestamp as report value (ISO 8601 UTC, see :mod:`fencelens.model.report`)."""
    return time.isoformat(timespec="milliseconds")


def drop_impossible_fixes(fixes: pd.DataFrame) -> tuple[pd.DataFrame, list[Finding]]:
    """Remove impossible coordinates first, then repeated (animal, time) pairs.

    Repeats with different coordinates are counted separately; the first is kept.
    """
    is_invalid = ~is_plausible_position(fixes["lat"], fixes["lon"])
    valid = fixes[~is_invalid]
    is_repeat = valid.duplicated(["animal", "time"])
    is_conflict = is_repeat & ~valid.duplicated(["animal", "time", "lat", "lon"])
    conflicts = valid[is_conflict].head(N_REPORT_EXAMPLES)
    examples = tuple(
        {"animal": animal, "time_at": format_utc(time)}
        for animal, time in zip(conflicts["animal"], conflicts["time"], strict=True)
    )
    findings = [
        Finding("invalid_positions", int(is_invalid.sum()), is_removal=True),
        Finding("duplicate_fixes", int((is_repeat & ~is_conflict).sum()), is_removal=True),
        Finding("conflicting_fixes", int(is_conflict.sum()), examples, is_removal=True),
    ]
    return valid[~is_repeat].reset_index(drop=True), findings


def clean_cue_events(events: pd.DataFrame) -> tuple[pd.DataFrame, list[Finding]]:
    """Keep one row per (animal, time, kind); clear impossible coordinates.

    A copy with a plausible position is preferred, so a 0°/0° copy of a
    logged minute never replaces the real one. Repeats with another
    ``n_cues`` than the kept row are counted as conflicts; the kept count stands.
    """
    key = ["animal", "time", "kind"]
    events = events.assign(_plausible=is_plausible_position(events["lat"], events["lon"]))
    events = events.sort_values(
        [*key, "_plausible"], ascending=[True, True, True, False], kind="stable"
    )
    is_repeat = events.duplicated(key)
    kept_count = events.groupby(key, sort=False)["n_cues"].transform("first")
    is_conflict = is_repeat & (events["n_cues"] != kept_count)
    kept = events[~is_repeat]
    is_invalid = (kept["lat"].notna() | kept["lon"].notna()) & ~kept["_plausible"]
    kept = kept.drop(columns="_plausible")
    kept.loc[is_invalid, ["lat", "lon"]] = np.nan
    findings = [
        Finding("duplicate_events", int((is_repeat & ~is_conflict).sum()), is_removal=True),
        Finding(
            "conflicting_events",
            int(is_conflict.sum()),
            describe_events(events[is_conflict]),
            is_removal=True,
        ),
        Finding("invalid_event_positions", int(is_invalid.sum()), is_removal=True),
    ]
    return sort_by_animal_time(kept), findings


def find_high_cue_counts(events: pd.DataFrame) -> list[Finding]:
    """Rows standing for more than ``MAX_CUES_PER_ROW`` cues; a counter may have jumped."""
    high = events[events["n_cues"] > MAX_CUES_PER_ROW]
    examples = describe_events(high.nlargest(N_REPORT_EXAMPLES, "n_cues"))
    return [Finding("high_cue_counts", len(high), examples, {"max_cues": MAX_CUES_PER_ROW})]


def describe_events(events: pd.DataFrame) -> tuple[dict[str, str | int], ...]:
    """Report examples (animal, time, kind, cues) for the first rows of ``events``."""
    first = events.head(N_REPORT_EXAMPLES)
    return tuple(
        {"animal": animal, "time_at": format_utc(time), "kind": kind, "cues": int(n_cues)}
        for animal, time, kind, n_cues in zip(
            first["animal"], first["time"], first["kind"], first["n_cues"], strict=True
        )
    )


def is_plausible_position(lat: pd.Series, lon: pd.Series) -> pd.Series:
    """False for missing values, out-of-range values and 0°/0° ("null island")."""
    in_range = lat.abs().le(MAX_LATITUDE) & lon.abs().le(MAX_LONGITUDE)
    return in_range & ~((lat == 0) & (lon == 0))


def compute_site_centre(rings: pd.DataFrame, fixes: pd.DataFrame) -> tuple[float, float] | None:
    """Median (lat, lon) of the border centres, so every fence version counts once.

    Falls back to the median of the fixes, then to None.
    """
    borders = rings.loc[rings["kind"] == FenceKind.BORDER.value, "coordinates"]
    if not borders.empty:
        centres = np.array([np.mean(ring[:-1], axis=0) for ring in borders])
        return float(np.median(centres[:, 1])), float(np.median(centres[:, 0]))
    if fixes.empty:
        return None
    return float(fixes["lat"].median()), float(fixes["lon"].median())


def find_fix_gaps(fixes: pd.DataFrame) -> list[Finding]:
    """Gaps between consecutive fixes of one animal longer than ``MAX_FIX_GAP_MINUTES``."""
    gap = fixes.groupby("animal")["time"].diff()
    is_long = gap > pd.Timedelta(minutes=MAX_FIX_GAP_MINUTES)
    longest = gap[is_long].sort_values(ascending=False).head(N_REPORT_EXAMPLES)
    examples = tuple(
        {
            "animal": fixes.at[i, "animal"],
            "start_at": format_utc(fixes.at[i, "time"] - gap[i]),
            "end_at": format_utc(fixes.at[i, "time"]),
            "hours": round(gap[i].total_seconds() * HOURS_PER_SECOND, 1),
        }
        for i in longest.index
    )
    return [Finding("fix_gaps", int(is_long.sum()), examples, {"minutes": MAX_FIX_GAP_MINUTES})]


def find_sparse_animals(fixes: pd.DataFrame, animals: pd.DataFrame) -> list[Finding]:
    """Animals with fewer than ``MIN_FIXES_PER_ANIMAL`` fixes, fewest first."""
    counts = fixes["animal"].value_counts().reindex(animals["animal"], fill_value=0)
    sparse = counts[counts < MIN_FIXES_PER_ANIMAL].sort_values()
    examples = tuple(
        {"animal": animal, "fixes": int(count)}
        for animal, count in sparse.head(N_REPORT_EXAMPLES).items()
    )
    return [Finding("sparse_animals", len(sparse), examples, {"min_fixes": MIN_FIXES_PER_ANIMAL})]


def find_fixes_far_from_site(
    fixes: pd.DataFrame, centre: tuple[float, float] | None
) -> list[Finding]:
    """Fixes far from the site, typically before or after the collars were deployed."""
    if centre is None or fixes.empty:
        return []
    distance = compute_distance_km(fixes["lat"].to_numpy(), fixes["lon"].to_numpy(), centre)
    far = fixes[distance > FAR_FROM_SITE_KM]
    per_animal = far.groupby("animal")["time"].agg(["size", "min", "max"])
    per_animal = per_animal.sort_values("size", ascending=False).head(N_REPORT_EXAMPLES)
    examples = tuple(
        {
            "animal": animal,
            "fixes": int(row["size"]),
            "first_on": format_utc(row["min"]),
            "last_on": format_utc(row["max"]),
        }
        for animal, row in per_animal.iterrows()
    )
    return [Finding("fixes_far_from_site", len(far), examples, {"km": FAR_FROM_SITE_KM})]


def find_unknown_fence_names(events: pd.DataFrame, fences: pd.DataFrame) -> list[Finding]:
    """Cue events that name a fence the fence file does not contain.

    Skipped when the import has no fences at all.
    """
    if fences.empty:
        return []
    named = events["fence_name"].fillna("")
    unknown = named[(named != "") & ~named.isin(set(fences["name"]))]
    examples = tuple(
        {"name": name, "events": int(count)}
        for name, count in unknown.value_counts().head(N_REPORT_EXAMPLES).items()
    )
    return [Finding("unknown_fence_names", len(unknown), examples)]


def find_reused_fence_names(fences: pd.DataFrame) -> list[Finding]:
    """Names shared by several fence versions, most versions first."""
    versions = fences["name"].value_counts()
    reused = versions[versions > 1]
    examples = tuple(
        {"name": name, "versions": int(count)}
        for name, count in reused.head(N_REPORT_EXAMPLES).items()
    )
    return [Finding("reused_fence_names", len(reused), examples)]
