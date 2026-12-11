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


def build_animals(fixes: pd.DataFrame, events: pd.DataFrame) -> pd.DataFrame:
    """One row per animal with its collar, from fixes (with ``collar_id``) and events.

    Animals seen only in events have no collar id.

    Raises:
        ImportFormatError: If an animal wore several collars (not supported yet).
    """
    collars = fixes[["animal", "collar_id"]].drop_duplicates()
    swapped = collars.loc[collars["animal"].duplicated(), "animal"]
    if not swapped.empty:
        animal = swapped.iloc[0]
        worn = ", ".join(collars.loc[collars["animal"] == animal, "collar_id"])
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
