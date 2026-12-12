# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — fences.geometry                                     ║
# ║  « degrees in, metres out »                                      ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Local projection (vendor-copied from DaVaSus);                  ║
# ║  inside, outside, exclusion zone, distance.                      ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Fence polygons in local metres: where a position lies and how far from the line.

A fence version is one or more border rings and any number of exclusion
rings; the allowed area is inside a border and outside every exclusion
zone. Rings come as JSON lists of [lon, lat], closed (first point = last
point).
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import dataclass
from enum import IntEnum

import numpy as np
import pandas as pd

from fencelens.constants import EARTH_RADIUS_KM
from fencelens.model.vocabulary import FenceKind

EARTH_RADIUS_M = EARTH_RADIUS_KM * 1000.0
# Points per vectorised block; points × edges booleans stay a few MB.
CHUNK_POINTS = 100_000
MIN_RING_CORNERS = 3


class Place(IntEnum):
    """Where a position lies relative to its active fence."""

    NO_FENCE = -1
    INSIDE = 0
    OUTSIDE = 1
    EXCLUDED = 2


@dataclass(frozen=True)
class LocalProjection:
    """Equirectangular projection centred on (``lat0``, ``lon0``).

    Vendor-copied from DaVaSus ``vf.geometry``; the error stays well below
    collar GNSS precision over a few kilometres.
    """

    lat0: float
    lon0: float

    @classmethod
    def around(cls, fixes: pd.DataFrame) -> LocalProjection:
        """Centred on the median position: a stored centre far away would scale distances."""
        return cls(float(fixes["lat"].median()), float(fixes["lon"].median()))

    def to_metres(self, lat: np.ndarray, lon: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """East (x) and north (y) offsets in metres."""
        scale = np.pi / 180.0 * EARTH_RADIUS_M
        x = (np.asarray(lon, dtype=float) - self.lon0) * scale * np.cos(np.radians(self.lat0))
        y = (np.asarray(lat, dtype=float) - self.lat0) * scale
        return x, y

    def to_degrees(self, x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Latitude and longitude of local metres (inverse of :meth:`to_metres`)."""
        scale = np.pi / 180.0 * EARTH_RADIUS_M
        lat = self.lat0 + np.asarray(y, dtype=float) / scale
        lon = self.lon0 + np.asarray(x, dtype=float) / (scale * np.cos(np.radians(self.lat0)))
        return lat, lon


@dataclass(frozen=True)
class FenceShape:
    """One fence version in local metres; rings are (n, 2) arrays of closed corners."""

    borders: tuple[np.ndarray, ...]
    exclusions: tuple[np.ndarray, ...]

    @classmethod
    def from_rings(cls, rings: pd.DataFrame, projection: LocalProjection) -> FenceShape:
        """Shape from the ``fence_rings`` rows of one fence version.

        Raises:
            ValueError: If the version has no border ring of at least three corners.
        """
        by_kind = {
            kind: [
                parse_ring(text, projection) for text in group.sort_values("ring_no")["coordinates"]
            ]
            for kind, group in rings.groupby("kind")
        }
        if not by_kind.get(FenceKind.BORDER):
            raise ValueError("a fence version needs a border ring")
        return cls(tuple(by_kind[FenceKind.BORDER]), tuple(by_kind.get(FenceKind.EXCLUSION, ())))

    def place(self, x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Place per point and its depth: distance to the nearest fence line in metres,
        positive in a forbidden area (outside the border or in an exclusion zone),
        negative in the allowed area."""
        is_in_border = np.zeros(len(x), dtype=bool)
        is_excluded = np.zeros(len(x), dtype=bool)
        distance = np.full(len(x), np.inf)
        for ring in self.borders:
            is_in_border |= contains(ring, x, y)
            distance = np.minimum(distance, distance_to_ring(ring, x, y))
        for ring in self.exclusions:
            is_excluded |= contains(ring, x, y)
            distance = np.minimum(distance, distance_to_ring(ring, x, y))
        is_allowed = is_in_border & ~is_excluded
        place = np.where(
            is_allowed, Place.INSIDE, np.where(is_in_border, Place.EXCLUDED, Place.OUTSIDE)
        )
        return place.astype(np.int8), np.where(is_allowed, -distance, distance)


def parse_ring(text: str, projection: LocalProjection) -> np.ndarray:
    """A stored ring as (n, 2) local metres.

    Raises:
        ValueError: If the ring has fewer than three distinct corners.
    """
    points = np.asarray(json.loads(text), dtype=float).reshape(-1, 2)
    if len(np.unique(points, axis=0)) < MIN_RING_CORNERS:
        raise ValueError("a ring needs at least three corners")
    x, y = projection.to_metres(points[:, 1], points[:, 0])
    return np.column_stack([x, y])


def contains(ring: np.ndarray, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """True for points inside the closed ``ring`` (even-odd rule)."""
    x1, y1, x2, y2 = ring[:-1, 0], ring[:-1, 1], ring[1:, 0], ring[1:, 1]
    height = np.where(y2 == y1, np.inf, y2 - y1)
    inside = np.empty(len(x), dtype=bool)
    for block in chunks(len(x)):
        px, py = x[block, None], y[block, None]
        crosses = (y1 > py) != (y2 > py)
        x_cross = x1 + (py - y1) * (x2 - x1) / height
        inside[block] = (crosses & (px < x_cross)).sum(axis=1) % 2 == 1
    return inside


def distance_to_ring(ring: np.ndarray, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Distance from each point to the nearest edge of ``ring``."""
    x1, y1 = ring[:-1, 0], ring[:-1, 1]
    dx, dy = ring[1:, 0] - x1, ring[1:, 1] - y1
    length2 = np.maximum(dx * dx + dy * dy, np.finfo(float).tiny)
    distance = np.empty(len(x))
    for block in chunks(len(x)):
        px, py = x[block, None], y[block, None]
        along = np.clip(((px - x1) * dx + (py - y1) * dy) / length2, 0.0, 1.0)
        distance[block] = np.hypot(px - x1 - along * dx, py - y1 - along * dy).min(axis=1)
    return distance


def chunks(n: int) -> Iterator[slice]:
    for start in range(0, n, CHUNK_POINTS):
        yield slice(start, min(start + CHUNK_POINTS, n))
