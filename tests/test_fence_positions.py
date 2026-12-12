# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_fence_positions                                ║
# ║  « escapes beyond the GNSS error »                               ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Placing fixes and finding escape episodes.                      ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Placing positions on their active fence, and escape episodes."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from fence_data import CENTRE, FENCES, RINGS, at, build_events, build_fixes, to_degrees
from fencelens.fences.geometry import LocalProjection, Place
from fencelens.fences.positions import (
    build_shapes,
    find_contradicted_periods,
    find_escape_episodes,
    find_unusable_versions,
    place_fixes,
)
from fencelens.fences.timeline import build_fence_timeline

PROJECTION = LocalProjection(*CENTRE)


def placed(fixes=None):
    periods = build_fence_timeline(build_events(), FENCES, (at(0), at(72))).periods
    shapes = build_shapes(RINGS, PROJECTION)
    periods = periods.assign(
        shape=[None if pd.isna(f) else shapes[int(f)] for f in periods["fence_id"]]
    )
    return place_fixes(build_fixes() if fixes is None else fixes, periods, PROJECTION)


def test_positions_get_the_fence_of_their_time():
    result = placed()
    switching = result["time"].between(at(50), at(50.4))
    assert (result.loc[switching, "place"] == Place.NO_FENCE).all()
    assert result.loc[switching, "fence_id"].isna().all()
    late = result[result["time"] >= at(52)]
    assert (late["place"] == Place.INSIDE).all() and (late["fence_id"] == 3).all()


def test_an_escape_seen_from_inside_is_an_episode():
    episodes = find_escape_episodes(placed())
    assert len(episodes) == 1
    episode = episodes.iloc[0]
    assert (episode["animal_id"], episode["n_fixes"], episode["fence_id"]) == (1, 3, 1)
    assert episode["max_depth_m"] == pytest.approx(30.0, abs=0.01)
    assert (episode["start_time"], episode["end_time"]) == (
        at(20),
        at(20) + pd.Timedelta(minutes=20),
    )


def test_no_escape_when_already_outside_shallow_or_after_a_gap():
    fixes = build_fixes()
    hours = (fixes["time"] - at(0)).dt.total_seconds() / 3600
    lat, _ = to_degrees(0.0, 205.0)
    shallow = (fixes["animal_id"] == 1) & hours.between(20, 20.4)
    fixes.loc[shallow, "lat"] = lat
    after_gap = (fixes["animal_id"] == 2) & hours.between(10, 12)
    fixes = fixes[~after_gap | (hours >= 11.9)]
    lat, _ = to_degrees(0.0, 260.0)
    fixes.loc[(fixes["animal_id"] == 2) & hours.between(11.9, 12.1), "lat"] = lat
    assert find_escape_episodes(placed(fixes)).empty


def test_versions_without_a_usable_border_are_left_out_and_reported():
    broken = RINGS[~((RINGS["fence_id"] == 3) & (RINGS["kind"] == "border"))]
    two_corners = pd.DataFrame([(4, "border", 0, "[[10.0, 50.0], [10.001, 50.0], [10.0, 50.0]]")])
    rings = pd.concat(
        [broken[broken["fence_id"] != 4], two_corners.set_axis(RINGS.columns, axis=1)]
    )
    shapes = build_shapes(rings, PROJECTION)
    assert sorted(shapes) == [1, 2]
    finding = find_unusable_versions(FENCES, shapes)
    assert [example["name"] for example in finding.examples] == ["Spare", "South"]


def test_depth_is_negative_inside():
    result = placed()
    inside = result[result["place"] == Place.INSIDE]
    assert (inside["depth_m"] < 0).all() and np.isfinite(inside["depth_m"]).all()


def test_a_single_position_outside_is_no_escape():
    fixes = build_fixes()
    hours = (fixes["time"] - at(0)).dt.total_seconds() / 3600
    first = fixes["animal_id"] == 1
    inside_lat = fixes.loc[first & (hours == 0), "lat"].iloc[0]
    fixes.loc[first & hours.between(20.1, 20.4), "lat"] = inside_lat
    assert find_escape_episodes(placed(fixes)).empty


def test_positions_carry_the_name_of_a_clear_period():
    result = placed()
    assert set(result.loc[result["time"] >= at(52), "fence_name"]) == {"South"}
    assert result.loc[result["time"].between(at(50), at(50.4)), "fence_name"].isna().all()


def test_periods_most_positions_contradict_are_reported():
    assert find_contradicted_periods(placed(), result_periods()).count == 0
    moved = build_fixes()
    moved.loc[moved["time"] >= at(52), "lat"] += 0.01  # about 1 km north of South
    finding = find_contradicted_periods(placed(moved), result_periods())
    assert finding.count == 1 and finding.examples[0]["name"] == "South"
    assert finding.examples[0]["percent"] == 5  # 12 positions before the move at 52 h


def result_periods():
    return build_fence_timeline(build_events(), FENCES, (at(0), at(72))).periods
