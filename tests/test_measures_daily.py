# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_measures_daily                                 ║
# ║  « a dead collar is missing, not quiet »                         ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Counts, coverage, distance and fence state.                     ║
# ╚══════════════════════════════════════════════════════════════════╝
"""The daily table of the synthetic site."""

from __future__ import annotations

import numpy as np
import pytest

from fence_data import build_site_inputs
from fencelens.measures.pipeline import run_derive


@pytest.fixture(scope="module")
def daily():
    return run_derive(build_site_inputs()).daily.set_index(["animal_id", "day"])


def test_a_day_without_positions_is_missing_not_quiet(daily):
    dead = daily.loc[(2, "2026-06-02")]
    assert dead["n_fixes"] == 0 and dead["fix_coverage"] == 0.0
    assert np.isnan(dead["sound_cues"]) and np.isnan(dead["distance_km"])
    assert np.isnan(dead["escape_episodes"])


def test_cues_success_ratio_and_escapes(daily):
    first = daily.loc[(1, "2026-06-01")]
    assert (first["sound_cues"], first["pulses"], first["escape_events"]) == (3.0, 1.0, 0.0)
    assert first["success_ratio"] == pytest.approx(2 / 3)
    assert first["escape_episodes"] == 1.0
    assert np.isnan(daily.loc[(2, "2026-06-01"), "success_ratio"])


def test_positions_coverage_distance_and_fence_state(daily):
    first = daily.loc[(1, "2026-06-01")]
    assert first["n_fixes"] == 132
    assert first["fix_coverage"] == pytest.approx(132 / 144)
    assert first["distance_km"] == pytest.approx(0.26, abs=1e-3)
    assert first["share_fence_unknown"] == pytest.approx(12 / 132)
    assert first["share_outside"] == pytest.approx(3 / 120)
    assert daily.loc[(1, "2026-06-03"), "fence_names"] == "North; South"


def test_space_weather_marks_storm_days(daily):
    assert daily.loc[(1, "2026-06-01"), "hp30_max"] == 2.0
    assert daily.loc[(1, "2026-06-02"), "is_gnss_storm"] == 1
    assert np.isnan(daily.loc[(1, "2026-06-01"), "air_temp_mean"])


def test_escape_episodes_are_missing_where_no_position_has_a_place():
    inputs = build_site_inputs()
    no_polygons = type(inputs)(**{**inputs.__dict__, "rings": inputs.rings.iloc[:0]})
    daily = run_derive(no_polygons).daily.set_index(["animal_id", "day"])
    first = daily.loc[(1, "2026-06-01")]
    assert np.isnan(first["escape_episodes"]) and np.isnan(first["share_outside"])
    assert first["fence_names"] == "North" and first["sound_cues"] == 3.0


def test_distance_ignores_row_order_and_gnss_jumps():
    inputs = build_site_inputs()
    baseline = run_derive(inputs).daily["distance_km"]
    shuffled = inputs.fixes.sample(frac=1, random_state=3)
    jumped = shuffled.copy()
    jumped.loc[jumped.index[5], "lat"] += 1.0
    for fixes in (shuffled, jumped):
        daily = run_derive(type(inputs)(**{**inputs.__dict__, "fixes": fixes})).daily
        assert daily["distance_km"].fillna(-1).tolist() == pytest.approx(
            baseline.fillna(-1).tolist(), abs=1e-9
        )
