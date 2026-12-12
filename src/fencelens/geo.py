# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — geo                                                 ║
# ║  « distances on a round Earth »                                  ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Vectorised haversine distances.                                 ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Distances on the Earth's surface, vectorised over arrays."""

from __future__ import annotations

import numpy as np

from fencelens.constants import EARTH_RADIUS_KM


def compute_distance_km(
    lat: np.ndarray, lon: np.ndarray, origin: tuple[float, float]
) -> np.ndarray:
    """Great-circle (haversine) distance from ``origin`` = (lat, lon) to each point."""
    return compute_haversine_km((np.asarray(lat), np.asarray(lon)), origin)


def compute_step_km(lat: np.ndarray, lon: np.ndarray) -> np.ndarray:
    """Distance from each point to the one before it; NaN for the first."""
    lat, lon = np.asarray(lat, dtype=float), np.asarray(lon, dtype=float)
    steps = compute_haversine_km((lat[1:], lon[1:]), (lat[:-1], lon[:-1]))
    return np.r_[np.nan, steps]


def compute_haversine_km(points: tuple, origins: tuple) -> np.ndarray:
    """Haversine distance between ``points`` and ``origins``, each (lat, lon), broadcast."""
    lat1, lon1 = np.radians(origins[0]), np.radians(origins[1])
    lat2, lon2 = np.radians(points[0]), np.radians(points[1])
    half_chord = (
        np.sin((lat2 - lat1) / 2) ** 2
        + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    )
    return 2 * EARTH_RADIUS_KM * np.arcsin(np.sqrt(half_chord))
