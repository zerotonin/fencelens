# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_fence_geometry                                 ║
# ║  « inside is inside »                                            ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Projection, rings, exclusion zones, distances.                  ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Projection, rings, exclusion zones and distances to the fence line."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from fence_data import CENTRE, RINGS, ring, to_degrees
from fencelens.fences.geometry import (
    FenceShape,
    LocalProjection,
    Place,
    contains,
    distance_to_ring,
    parse_ring,
)

PROJECTION = LocalProjection(*CENTRE)


def test_projection_gives_metres():
    lat, lon = to_degrees(300.0, -40.0)
    x, y = PROJECTION.to_metres(np.array([lat]), np.array([lon]))
    assert x[0] == pytest.approx(300.0) and y[0] == pytest.approx(-40.0)


def test_inside_and_distance_to_a_square():
    square = parse_ring(ring(0, 0, 100, 100), PROJECTION)
    x, y = np.array([50.0, 150.0, 50.0]), np.array([50.0, 50.0, 99.0])
    assert contains(square, x, y).tolist() == [True, False, True]
    assert distance_to_ring(square, x, y) == pytest.approx([50.0, 50.0, 1.0], abs=1e-6)


def test_exclusion_zones_are_forbidden_and_depth_is_signed():
    shape = FenceShape.from_rings(RINGS[RINGS["fence_id"] == 3], PROJECTION)
    x = np.array([150.0, 75.0, 150.0])
    y = np.array([-150.0, -225.0, 0.0])
    place, depth = shape.place(x, y)
    assert place.tolist() == [Place.INSIDE, Place.EXCLUDED, Place.OUTSIDE]
    assert depth == pytest.approx([-50.0, 25.0, 100.0], abs=1e-6)


def test_a_fence_needs_a_border():
    exclusion_only = pd.DataFrame([(9, "exclusion", 1, ring(0, 0, 1, 1))], columns=RINGS.columns)
    with pytest.raises(ValueError, match="border"):
        FenceShape.from_rings(exclusion_only, PROJECTION)
