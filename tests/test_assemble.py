# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_assemble                                       ║
# ║  « collars and rings »                                           ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Animal list, collar swaps, ring order and checks.               ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Shared assembly: animals with their collars, rings in corner order."""

from __future__ import annotations

import pandas as pd
import pytest

from fencelens.errors import ImportFormatError
from fencelens.importers.assemble import (
    build_animals,
    build_counted_events,
    build_empty_events,
    build_empty_fences,
    build_rings,
)

FIXES = pd.DataFrame(
    {"animal": ["a", "a", "b"], "collar_id": ["c-1", "c-1", "c-2"], "source": "positions.csv"}
)
EVENTS = pd.DataFrame({"animal": ["a", "z"]})


def test_animals_come_from_fixes_and_events():
    animals = build_animals(FIXES, EVENTS)
    assert animals["animal"].tolist() == ["a", "b", "z"]
    assert animals["collar_id"].isna().tolist() == [False, False, True]


def test_an_animal_with_two_collars_is_refused():
    swapped = FIXES.assign(collar_id=["c-1", "c-9", "c-2"])
    with pytest.raises(
        ImportFormatError, match="positions.csv: animal a wore several collars \\(c-1, c-9\\)"
    ):
        build_animals(swapped, EVENTS)


def corners(seq):
    square = {1: (0.0, 0.0), 2: (1.0, 0.0), 3: (1.0, 1.0), 4: (0.0, 1.0), 5: (0.0, 0.0)}
    return pd.DataFrame(
        [("f1", "border", 0, n, *square[n]) for n in seq],
        columns=["fence", "kind", "ring_no", "point_seq", "lon", "lat"],
    )


def test_rings_follow_the_corner_order():
    rings = build_rings(corners([5, 2, 1, 4, 3]), "fences.csv")
    assert rings["coordinates"].iloc[0] == (
        (0.0, 0.0),
        (1.0, 0.0),
        (1.0, 1.0),
        (0.0, 1.0),
        (0.0, 0.0),
    )


@pytest.mark.parametrize(
    ("seq", "problem"), [([1, 2, 3, 4], "is not closed"), ([1, 2, 5], "has 3 points")]
)
def test_broken_rings_name_the_file(seq, problem):
    with pytest.raises(
        ImportFormatError, match=f"fences.csv: ring 'border' of fence 'f1' {problem}"
    ):
        build_rings(corners(seq), "fences.csv")


def test_counted_events_get_one_row_per_kind_and_interval_with_cues():
    rows = pd.DataFrame(
        {
            "animal": ["a", "a"],
            "time": pd.to_datetime(["2026-06-01T08:00Z", "2026-06-01T08:01Z"]),
            "fence_name": "P",
            "lat": 50.0,
            "lon": 10.0,
            "source": "m.csv",
        }
    )
    counts = {"sound": pd.Series([2, 0]), "pulse": pd.Series([1, 1])}
    events = build_counted_events(rows, counts)
    assert list(zip(events["kind"], events["n_cues"], strict=True)) == [
        ("sound", 2),
        ("pulse", 1),
        ("pulse", 1),
    ]


def test_empty_tables_have_the_bundle_types():
    fences, rings = build_empty_fences()
    events = build_empty_events()
    assert str(fences["version_time"].dtype) == "datetime64[ms, UTC]"
    assert fences.empty and rings.empty and events.empty
    assert events["n_cues"].dtype == int
