# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_geo                                            ║
# ║  « a degree is about 111 km »                                    ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Great-circle distances.                                         ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Great-circle distances."""

from __future__ import annotations

import numpy as np
import pytest

from fencelens.geo import compute_distance_km


def test_one_degree_of_latitude_is_about_111_km():
    distance = compute_distance_km(np.array([51.0]), np.array([10.0]), (50.0, 10.0))
    assert distance[0] == pytest.approx(111.2, abs=0.1)


def test_distance_to_the_origin_is_zero():
    assert compute_distance_km(np.array([50.0]), np.array([10.0]), (50.0, 10.0))[0] == 0
