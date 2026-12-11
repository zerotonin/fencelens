# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — importers.assemble                                  ║
# ║  « the same rules for every vendor »                             ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Animals with their collars, closed fence rings.                 ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Build shared tables from parsed rows; the same rules for every vendor."""

from __future__ import annotations

import pandas as pd

from fencelens.errors import ImportFormatError
from fencelens.model.bundle import validate_rings

RING_COLUMNS = ["fence", "kind", "ring_no", "coordinates"]
EVENT_CONTEXT_COLUMNS = ["animal", "time", "fence_name", "lat", "lon", "source"]


def build_animals(fixes: pd.DataFrame, events: pd.DataFrame) -> pd.DataFrame:
    """One row per animal with its collar, from fixes (with ``collar_id``) and events.

    Animals seen only in events have no collar id; an animal's collar id is
    given in all its fixes or in none.

    Raises:
        ImportFormatError: If an animal wore several collars (not supported yet)
            or has fixes with and without a collar id.
    """
    collars = fixes[["animal", "collar_id"]].drop_duplicates()
    has_collar = collars.loc[collars["collar_id"].notna(), "animal"]
    mixed = collars.loc[collars["collar_id"].isna() & collars["animal"].isin(has_collar), "animal"]
    if not mixed.empty:
        raise ImportFormatError(
            fixes["source"].iloc[0],
            f"animal {mixed.iloc[0]} has positions with and without a collar id",
        )
    swapped = collars.loc[collars["animal"].duplicated(), "animal"]
    if not swapped.empty:
        animal = swapped.iloc[0]
        worn = ", ".join(collars.loc[collars["animal"] == animal, "collar_id"].astype(str))
        raise ImportFormatError(
            fixes["source"].iloc[0], f"animal {animal} wore several collars ({worn})"
        )
    event_only = sorted(set(events["animal"]) - set(collars["animal"]))
    extra = pd.DataFrame({"animal": event_only, "collar_id": [None] * len(event_only)})
    animals = pd.concat([collars, extra], ignore_index=True)
    return animals.astype({"animal": str}).sort_values("animal", ignore_index=True)


def build_rings(points: pd.DataFrame, source: str) -> pd.DataFrame:
    """Rings from corner rows with fence, kind, ring_no, point_seq, lon and lat.

    Corners are ordered by ``point_seq``.

    Raises:
        ImportFormatError: If a ring is open or has too few corners.
    """
    ordered = points.sort_values(["fence", "kind", "ring_no", "point_seq"], kind="stable")
    rows = [
        (
            fence,
            kind,
            int(ring_no),
            tuple(zip(ring["lon"].tolist(), ring["lat"].tolist(), strict=True)),
        )
        for (fence, kind, ring_no), ring in ordered.groupby(["fence", "kind", "ring_no"], sort=True)
    ]
    rings = pd.DataFrame(rows, columns=RING_COLUMNS).astype({"fence": str})
    try:
        validate_rings(rings)
    except ValueError as error:
        raise ImportFormatError(source, str(error)) from None
    return rings


def build_counted_events(rows: pd.DataFrame, counts: dict[str, pd.Series]) -> pd.DataFrame:
    """Cue events from per-interval counts: one row per kind wherever its count is above 0.

    Args:
        rows:   One row per interval with animal, time, fence_name, lat, lon, source.
        counts: Shared cue kind → whole-number counts aligned with ``rows``.
    """
    parts = [
        rows.loc[n_cues > 0, EVENT_CONTEXT_COLUMNS].assign(kind=kind, n_cues=n_cues[n_cues > 0])
        for kind, n_cues in counts.items()
    ]
    events = pd.concat(parts, ignore_index=True)
    return events.astype({"kind": str, "n_cues": int})


def build_empty_fences() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Fence and ring tables without rows, for exports that hold no fence polygons."""
    fences = pd.DataFrame(
        {
            "fence": pd.Series(dtype=str),
            "name": pd.Series(dtype=str),
            "version_time": pd.Series(dtype="datetime64[ms, UTC]"),
            "source": pd.Series(dtype=str),
        }
    )
    rings = pd.DataFrame({column: pd.Series(dtype=object) for column in RING_COLUMNS})
    return fences, rings.astype({"fence": str, "kind": str, "ring_no": int})


def build_empty_events() -> pd.DataFrame:
    """A cue-event table without rows, for exports that hold no cue events."""
    return pd.DataFrame(
        {
            "animal": pd.Series(dtype=str),
            "time": pd.Series(dtype="datetime64[ms, UTC]"),
            "kind": pd.Series(dtype=str),
            "n_cues": pd.Series(dtype=int),
            "fence_name": pd.Series(dtype=str),
            "lat": pd.Series(dtype=float),
            "lon": pd.Series(dtype=float),
            "source": pd.Series(dtype=str),
        }
    )
