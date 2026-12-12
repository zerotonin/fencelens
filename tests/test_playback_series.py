# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_playback_series                                ║
# ║  « today, so far, and all along »                                ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Cues today, held positions, timeline series,                    ║
# ║  runs, trails, footprint and export table.                       ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Series of the dashboard: cues today, held positions, timeline, runs, trails."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from fence_data import START, at, to_degrees
from fencelens.model.vocabulary import CueKind
from fencelens.playback.series import (
    FOOTPRINT_MAX_BINS,
    build_step_table,
    build_timeline_series,
    compute_cues_so_far,
    compute_cues_today,
    compute_footprint,
    compute_positions,
    compute_trails,
    find_flag_runs,
    find_next_cue,
    find_silent_runs,
    find_storm_runs,
    locate_steps,
    summarise_herd_bins,
)
from fencelens.playback.view import NO_FIX
from playback_data import build_view


@pytest.fixture(scope="module")
def view():
    return build_view(with_weather=True)


def test_cues_today_start_at_local_midnight(view):
    # 2 June 00:00 CEST is 1 June 22:00 UTC; the cues of hours 2, 10, 20 are on 1 June.
    before = view.step_of(at(21.9))
    after = view.step_of(at(22.1))
    assert compute_cues_today(view, before).sound[0] == 3
    assert compute_cues_today(view, after).sound[0] == 0
    assert compute_cues_so_far(view, after).sound[0] == 3


def test_success_ratio_counts_sound_cues_without_pulse(view):
    cues = compute_cues_today(view, view.step_of(at(21)))
    assert cues.success_ratio[0] == pytest.approx(2 / 3)
    assert np.isnan(cues.success_ratio[1])


def test_last_position_is_held_for_the_hold_time_then_dropped(view):
    # Animal 2 sends nothing from hour 22 to 46.
    held = compute_positions(view, view.step_of(at(22.25)))
    assert held.is_shown[1] and held.age_steps[1] == 2
    assert compute_positions(view, view.step_of(at(21.9))).age_steps[1] == 0
    gone = compute_positions(view, view.step_of(at(23)))
    assert not gone.is_shown[1] and gone.place[1] == NO_FIX and np.isnan(gone.x[1])


def test_timeline_series_per_hour(view):
    series = build_timeline_series(view, "1h")
    assert series["position_share"].iloc[0] == 1.0
    assert series["position_share"].loc[at(30)] == 0.5
    assert series[CueKind.SOUND.value].sum() == 8
    assert series["hp30"].loc[at(24)] == 7.0


def test_storm_runs_cover_the_half_hour_of_a_high_hp30(view):
    assert find_storm_runs(view) == [(at(24), at(24.5))]


def test_flag_runs_end_exclusive():
    steps = pd.date_range(START, periods=5, freq="10min")
    runs = find_flag_runs(np.array([0, 1, 1, 0, 1]), steps)
    assert runs == [(at(1 / 6), at(0.5)), (at(4 / 6), at(5 / 6))]


def test_silent_runs_need_every_animal_quiet_for_over_an_hour(view):
    assert find_silent_runs(view) == []


def test_next_cue_in_both_directions(view):
    k = view.step_of(at(5))
    assert view.steps[find_next_cue(view, k, 1)] == at(10)
    assert view.steps[find_next_cue(view, k, -1)] == at(2)
    assert find_next_cue(view, view.n_steps - 1, 1) is None


def test_trails_separate_animals_with_gaps(view):
    x, _ = compute_trails(view, view.step_of(at(10)), 3)
    assert len(x) == 2 * (4 + 1) and np.isnan(x[4]) and np.isnan(x[-1])
    assert compute_trails(view, 5, 0)[0].size == 0


def test_footprint_covers_the_positions(view):
    counts, (x0, x1, y0, y1) = compute_footprint(view, 5.0)
    # Both paddocks (y 0 and -250 in the view's metres); the short escape is an outer 1 %.
    assert counts.sum() > 0.9 * np.isfinite(view.x_m).sum()
    assert x0 <= np.nanmin(view.x_m) and np.nanmax(view.x_m) <= x1
    assert y0 <= -250 and y1 >= 0


def test_footprint_leaves_out_far_strays_and_caps_its_grid():
    view = build_view()
    x, y = view.x_m.copy(), view.y_m.copy()
    x[0, 0], y[0, 0] = -40_000.0, -40_000.0
    counts, (x0, _, y0, _) = compute_footprint(replace(view, x_m=x, y_m=y), 0.01)
    assert x0 > -1000 and y0 > -1000
    assert max(counts.shape) <= FOOTPRINT_MAX_BINS + 1


def test_step_table_gives_degrees_back(view):
    table = build_step_table(view, view.step_of(at(10)))
    lat, lon = to_degrees(100.0, 100.0)
    assert table["lat"].iloc[0] == pytest.approx(lat, abs=1e-6)
    assert table["lon"].iloc[0] == pytest.approx(lon, abs=1e-6)
    assert table["place"].tolist() == ["inside", "inside"]


def test_locate_steps_does_not_clip_early_times(view):
    times = pd.Series([view.steps[0] - view.step, view.steps[0], view.steps[3] + view.step / 2])
    assert locate_steps(view, times).tolist() == [-1, 0, 3]


def test_herd_bins_average_walkers_and_pool_placed_positions():
    index = pd.MultiIndex.from_tuples(
        [(START, 1), (START, 2), (START + pd.Timedelta(hours=1), 1)], names=["bin", "animal_id"]
    )
    hours = pd.DataFrame(
        {
            "n_fixes": [6, 6, 3],
            "distance_km": [0.3, 0.1, 0.2],
            "n_placed": [6, 0, 0],
            "n_outside": [3, 0, 0],
        },
        index=index,
    )
    herd = summarise_herd_bins(hours, "1h", pd.Timestamp(0, tz="UTC"))
    assert herd["distance_m"].tolist() == [200.0, 200.0]
    assert herd["share_outside"].iloc[0] == 0.5 and np.isnan(herd["share_outside"].iloc[1])
