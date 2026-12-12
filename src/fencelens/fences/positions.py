# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — fences.positions                                    ║
# ║  « inside, outside, and how far »                                ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Each position against its active fence;                         ║
# ║  escape episodes beyond the GNSS error.                          ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Each position against the fence active at its time, and escape episodes.

Positions in a switch window or before the first known fence get no place:
measuring them against a guessed fence would count escapes that never were.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from fencelens.constants import (
    ESCAPE_MIN_DEPTH_M,
    ESCAPE_MIN_FIXES,
    FENCE_CONTRADICTED_INSIDE_SHARE,
    FENCE_CONTRADICTED_MIN_FIXES,
    MAX_FIX_GAP_MINUTES,
    N_REPORT_EXAMPLES,
)
from fencelens.fences.geometry import FenceShape, LocalProjection, Place
from fencelens.model.derived import EPISODE_COLUMNS
from fencelens.model.report import Finding
from fencelens.model.times import to_utc_ns
from fencelens.model.vocabulary import FenceStatus

FORBIDDEN = (Place.OUTSIDE, Place.EXCLUDED)
PERCENT = 100


def build_shapes(rings: pd.DataFrame, projection: LocalProjection) -> dict[int, FenceShape]:
    """Every usable fence version of a site in local metres.

    A version without a border ring of three corners is left out; positions
    under it get no place, and :func:`find_unusable_versions` reports it.
    """
    shapes = {}
    for fence_id, group in rings.groupby("fence_id"):
        try:
            shapes[int(fence_id)] = FenceShape.from_rings(group, projection)
        except ValueError:
            continue
    return shapes


def attach_shapes(periods: pd.DataFrame, shapes: dict[int, FenceShape]) -> pd.DataFrame:
    """``periods`` with the ``shape`` of each period's fence version (None without one)."""
    return periods.assign(
        shape=[None if pd.isna(fence) else shapes.get(int(fence)) for fence in periods["fence_id"]]
    )


def find_unusable_versions(fences: pd.DataFrame, shapes: dict[int, FenceShape]) -> Finding:
    """Fence versions stored without a usable border ring."""
    unusable = fences[~fences["fence_id"].isin(shapes)].sort_values("version_time")
    examples = tuple(
        {"name": row.name, "version_at": row.version_time.isoformat()}
        for row in unusable.head(N_REPORT_EXAMPLES).itertuples()
    )
    return Finding("fence_versions_without_border", len(unusable), examples)


def place_fixes(
    fixes: pd.DataFrame, periods: pd.DataFrame, projection: LocalProjection
) -> pd.DataFrame:
    """``fixes`` with their period, active fence name and version, ``place`` and ``depth_m``.

    Args:
        fixes:      animal_id, time, lat, lon.
        periods:    Fence periods in time order, with ``shape`` per row (or None).
        projection: Local projection of the site.
    """
    index = np.searchsorted(to_utc_ns(periods["start_time"]), to_utc_ns(fixes["time"]), "right")
    index = np.clip(index - 1, 0, None)
    x, y = projection.to_metres(fixes["lat"].to_numpy(), fixes["lon"].to_numpy())
    place = np.full(len(fixes), Place.NO_FENCE, dtype=np.int8)
    depth = np.full(len(fixes), np.nan)
    for k, shape in enumerate(periods["shape"]):
        is_here = index == k
        if shape is not None and is_here.any():
            place[is_here], depth[is_here] = shape.place(x[is_here], y[is_here])
    fence_ids = periods["fence_id"].astype("Float64").to_numpy(dtype=float, na_value=np.nan)
    is_clear = periods["status"].eq(FenceStatus.CLEAR).to_numpy()
    names = periods["fence_name"].where(is_clear).to_numpy(dtype=object)
    has_place = place != Place.NO_FENCE
    return fixes.assign(
        period_no=index,
        fence_name=names[index],
        fence_id=np.where(has_place, fence_ids[index], np.nan),
        place=place,
        depth_m=depth,
    )


def find_escape_episodes(placed: pd.DataFrame) -> pd.DataFrame:
    """Runs of positions in a forbidden area that reach deeper than the GNSS error.

    A run ends at a position in the allowed area, at a change of fence version
    and at a gap of more than ``MAX_FIX_GAP_MINUTES`` between positions. It is
    an escape only if the position before it, under the same fence version and
    without a gap, was inside: an animal already outside when a fence starts
    (a herd being moved) or after a gap has not been seen escaping. It needs
    ``ESCAPE_MIN_FIXES`` positions; a single one outside is a GNSS jump.
    """
    ordered = placed.sort_values(["animal_id", "time"], ignore_index=True)
    is_out = ordered["place"].isin(FORBIDDEN).to_numpy()
    is_break = (
        ordered["animal_id"].ne(ordered["animal_id"].shift())
        | ordered["fence_id"].ne(ordered["fence_id"].shift())
        | (ordered["time"].diff() > pd.Timedelta(minutes=MAX_FIX_GAP_MINUTES))
    ).to_numpy()
    was_out = np.r_[False, is_out[:-1]]
    starts = is_out & (~was_out | is_break)
    run = np.cumsum(starts)
    was_seen_inside = pd.Series(starts & ~is_break).groupby(run).transform("first").to_numpy()
    keep = is_out & was_seen_inside
    out = ordered[keep].assign(run=run[keep])
    episodes = out.groupby("run").agg(
        animal_id=("animal_id", "first"),
        start_time=("time", "min"),
        end_time=("time", "max"),
        n_fixes=("time", "size"),
        max_depth_m=("depth_m", "max"),
        fence_id=("fence_id", "first"),
    )
    is_escape = (episodes["max_depth_m"] >= ESCAPE_MIN_DEPTH_M) & (
        episodes["n_fixes"] >= ESCAPE_MIN_FIXES
    )
    episodes = episodes[is_escape]
    return episodes.astype({"fence_id": int}).reset_index(drop=True)[list(EPISODE_COLUMNS)]


def find_contradicted_periods(placed: pd.DataFrame, periods: pd.DataFrame) -> Finding:
    """Clear periods in which most placed positions lie outside the fence.

    Either the polygon is wrong (corners swapped, another paddock) or the
    herd left the fence and the timeline still holds it.
    """
    is_placed = placed["place"] != Place.NO_FENCE
    inside = (placed.loc[is_placed, "place"] == Place.INSIDE).groupby(
        placed.loc[is_placed, "period_no"]
    )
    summary = periods.assign(n_placed=inside.size(), share_inside=inside.mean())
    found = summary[
        (summary["n_placed"] >= FENCE_CONTRADICTED_MIN_FIXES)
        & (summary["share_inside"] < FENCE_CONTRADICTED_INSIDE_SHARE)
    ].sort_values("share_inside")
    examples = tuple(
        {
            "name": row.fence_name,
            "start_at": row.start_time.isoformat(),
            "end_at": row.end_time.isoformat(),
            "percent": round(row.share_inside * PERCENT),
        }
        for row in found.head(N_REPORT_EXAMPLES).itertuples()
    )
    return Finding(
        "contradicted_fence_periods",
        len(found),
        examples,
        {"percent": round(FENCE_CONTRADICTED_INSIDE_SHARE * PERCENT)},
    )
