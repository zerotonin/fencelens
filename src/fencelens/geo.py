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
    lat1, lon1 = np.radians(origin[0]), np.radians(origin[1])
    lat2, lon2 = np.radians(lat), np.radians(lon)
    half_chord = (
        np.sin((lat2 - lat1) / 2) ** 2
        + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    )
    return 2 * EARTH_RADIUS_KM * np.arcsin(np.sqrt(half_chord))
