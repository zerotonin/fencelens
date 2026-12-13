# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — demo.layout                                         ║
# ║  « paddocks, pond and the fortnight's plan »                     ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  The made-up site: centre, fence versions,                       ║
# ║  exclusion zone and the schedule of moves,                       ║
# ║  outages, escapes, hot days and the storm.                       ║
# ╚══════════════════════════════════════════════════════════════════╝
"""The made-up demo site: where it is, its paddocks, and what happens when.

Times are hours from ``START`` (UTC). Two paddocks in local metres around a
made-up centre: A is widened on day 5; B, with a pond as exclusion zone,
takes the herd on day 9. The herd wanders by day and rests at night.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from fencelens.fences.geometry import EARTH_RADIUS_M

SITE_NAME = "Demo"
TIME_ZONE = "Europe/Berlin"
CENTRE = (50.0, 10.0)
START = pd.Timestamp("2026-06-01T04:00Z")
DAYS = 14
N_ANIMALS = 10
STEP_MINUTES = 2
SEED = 2026
METRES_PER_DEGREE = np.pi / 180.0 * EARTH_RADIUS_M


@dataclass(frozen=True)
class Paddock:
    """One fence version: a rectangle in metres, optionally with a rectangular exclusion zone."""

    fence: str
    name: str
    saved_hour: float
    border: tuple[float, float, float, float]
    exclusion: tuple[float, float, float, float] | None = None
    # How far the herd's target wanders from the centre, as a share of the width and height.
    roam: float = 0.38

    @property
    def centre(self) -> tuple[float, float]:
        x0, y0, x1, y1 = self.border
        return (x0 + x1) / 2, (y0 + y1) / 2

    def is_forbidden(self, x: np.ndarray, y: np.ndarray) -> np.ndarray:
        """Outside the border or inside the exclusion zone."""
        outside = ~is_within(self.border, x, y)
        return outside | is_within(self.exclusion, x, y) if self.exclusion else outside


PADDOCKS = (
    Paddock("demo-a1", "Paddock A", -24.0, (0.0, 0.0, 300.0, 200.0)),
    Paddock("demo-a2", "Paddock A", 5 * 24 + 6.0, (0.0, 0.0, 400.0, 200.0)),
    Paddock(
        "demo-b1",
        "Paddock B",
        8 * 24 + 18.0,
        (0.0, -420.0, 320.0, -170.0),
        (235.0, -235.0, 295.0, -190.0),
        roam=0.22,  # the herd grazes beside the pond, not in it
    ),
)
MOVE_HOUR = 9 * 24 + 4.0
MOVE_HOURS = 1.0
# Collar outages: every collar (grey on the timeline), then one collar for half a day.
HERD_SILENT_HOURS = (6 * 24 + 22.0, 7 * 24 + 0.5)
ONE_SILENT = (6, 3 * 24 + 2.0, 3 * 24 + 14.0)
# Animals that break out: (animal, start hour, minutes outside).
ESCAPES = (
    (1, 2 * 24 + 9.0, 30),
    (4, 4 * 24 + 15.5, 20),
    (8, 11 * 24 + 10.0, 40),
    (3, 12 * 24 + 7.0, 24),
)
STORM_HOURS = (11 * 24 + 14.0, 11 * 24 + 18.0)
HOT_DAYS = (6, 9)


def is_within(
    box: tuple[float, float, float, float] | None, x: np.ndarray, y: np.ndarray
) -> np.ndarray:
    if box is None:
        return np.zeros_like(x, dtype=bool)
    x0, y0, x1, y1 = box
    return (x >= x0) & (x <= x1) & (y >= y0) & (y <= y1)


def active_paddock(hour: float) -> Paddock:
    """The fence version the herd is under at ``hour``."""
    if hour >= MOVE_HOUR:
        return PADDOCKS[2]
    return PADDOCKS[1] if hour >= PADDOCKS[1].saved_hour else PADDOCKS[0]


def to_degrees(x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Local metres east and north of ``CENTRE`` as latitude and longitude."""
    lat = CENTRE[0] + y / METRES_PER_DEGREE
    lon = CENTRE[1] + x / (METRES_PER_DEGREE * np.cos(np.radians(CENTRE[0])))
    return lat, lon


def build_fence_tables() -> tuple[pd.DataFrame, pd.DataFrame]:
    """The ``fences`` and ``fence_rings`` tables of the bundle."""
    fences = pd.DataFrame(
        [(p.fence, p.name, START + pd.Timedelta(hours=p.saved_hour)) for p in PADDOCKS],
        columns=["fence", "name", "version_time"],
    ).assign(source="demo")
    rings = [(p.fence, "border", 0, to_ring(p.border)) for p in PADDOCKS]
    rings += [(p.fence, "exclusion", 1, to_ring(p.exclusion)) for p in PADDOCKS if p.exclusion]
    return fences, pd.DataFrame(rings, columns=["fence", "kind", "ring_no", "coordinates"])


def to_ring(box: tuple[float, float, float, float]) -> tuple[tuple[float, float], ...]:
    x0, y0, x1, y1 = box
    lat, lon = to_degrees(np.array([x0, x1, x1, x0, x0]), np.array([y0, y0, y1, y1, y0]))
    return tuple(zip(lon.tolist(), lat.tolist(), strict=True))
