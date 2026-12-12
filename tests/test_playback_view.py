# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_playback_view                                  ║
# ║  « the grid tells the truth »                                    ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Steps, placements, cues, held positions,                        ║
# ║  weather and loading.                                            ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Site view: grid, placements, cues, hold, weather and loading."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from fence_data import START, at, build_site_inputs
from fencelens.errors import ProjectFileError
from fencelens.fences.geometry import Place
from fencelens.measures.pipeline import run_derive
from fencelens.model.project import ProjectFile
from fencelens.model.vocabulary import CueKind
from fencelens.playback.load import ensure_derived, load_site_view
from fencelens.playback.view import (
    NO_FIX,
    Grid,
    StoredResults,
    build_site_view,
    find_last_fix_steps,
    hold_space_weather,
)
from playback_data import ANIMALS, build_view


@pytest.fixture(scope="module")
def view():
    return build_view(with_weather=True)


def test_steps_follow_the_animals_fix_interval(view):
    assert view.step == pd.Timedelta(minutes=10)
    assert view.steps[0] == START and view.n_animals == 2
    assert view.labels == ("Ada", "Bea") and view.collars == ("", "C-2")


def test_positions_are_placed_against_the_fence_active_then(view):
    escape = view.step_of(at(20.2))
    assert view.place[escape, 0] == Place.OUTSIDE
    assert view.depth_m[escape, 0] == pytest.approx(30.0, abs=0.5)
    assert view.place[view.step_of(at(10)), 0] == Place.INSIDE
    after_move = view.step_of(at(60))
    assert view.place[after_move, 0] == Place.INSIDE
    assert view.y_m[after_move, 0] < view.y_m[escape, 0] - 300


def test_cues_land_in_their_step_and_add_up(view):
    assert view.cues[CueKind.SOUND][view.step_of(at(2)), 0] == 1
    assert view.cues[CueKind.SOUND].sum() == 8
    assert view.cues[CueKind.PULSE].sum() == 1


def test_cues_outside_the_positions_still_get_their_own_step():
    inputs = build_site_inputs()
    last_fix = inputs.fixes["time"].max()
    late = pd.DataFrame(
        {
            "animal_id": [1],
            "time": [last_fix + pd.Timedelta(days=2)],
            "kind": [CueKind.SOUND],
            "n_cues": [7],
            "fence_name": ["North"],
        }
    )
    inputs = replace(inputs, events=pd.concat([inputs.events, late], ignore_index=True))
    derived = run_derive(inputs)
    stored = StoredResults(derived.periods, derived.daily, derived.episodes, ANIMALS)
    view = build_site_view(inputs, stored)
    sound = view.cues[CueKind.SOUND]
    assert view.steps[-1] == late["time"].iloc[0].floor(view.step)
    assert sound[-1, 0] == 7 and sound[view.step_of(last_fix), 0] < 7
    assert (
        view.cue_totals[CueKind.SOUND][-1].sum()
        == inputs.events["n_cues"][inputs.events["kind"] == CueKind.SOUND].sum()
    )


def test_a_grid_ignores_times_after_its_last_step(view):
    grid = Grid(view.steps, pd.Index(view.animal_ids), view.projection)
    late = pd.DataFrame({"animal_id": [1, 1], "time": [view.steps[-1], view.steps[-1] + view.step]})
    _row, _col, is_inside = grid.locate(late)
    assert is_inside.tolist() == [True, False]


def test_find_last_fix_steps():
    place = np.array([[NO_FIX, 0], [1, NO_FIX], [NO_FIX, NO_FIX]], dtype=np.int8)
    assert find_last_fix_steps(place).tolist() == [[-1, 0], [1, 0], [1, 0]]


def test_space_weather_is_held_for_the_interval_it_labels():
    steps = pd.date_range(START, periods=30, freq="10min")
    space = pd.DataFrame({"time": [START], "hp30": [2.0], "ap30": [5.0], "kp": [1.0]})
    held = hold_space_weather(space, steps)
    assert held["hp30"].notna().sum() == 3
    assert held["kp"].notna().sum() == 18


def test_space_weather_without_values_is_all_missing():
    steps = pd.date_range(START, periods=3, freq="10min")
    empty = pd.DataFrame(columns=["time", "hp30", "ap30", "kp"])
    assert hold_space_weather(empty, steps).isna().all().all()


def test_weather_is_indexed_by_the_hour_start(view):
    assert view.weather.index[0] == START
    assert view.weather["thi"].notna().all()


def test_load_site_view_needs_derived_measures(project_path):
    with ProjectFile.open(project_path) as project:
        with pytest.raises(ProjectFileError, match="derive them first"):
            load_site_view(project, "Demo")
        assert ensure_derived(project, "Demo") is not None
        assert ensure_derived(project, "Demo") is None
        view = load_site_view(project, "Demo")
    assert view.n_animals == len(view.labels) > 0


def test_a_clicked_time_with_sub_second_digits_finds_its_step(view):
    clicked = view.steps[5].timestamp() + 0.123456789
    assert view.step_of(pd.Timestamp(clicked, unit="s", tz="UTC")) == 5
