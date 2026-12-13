# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_demo                                           ║
# ║  « what the help promises is in it »                             ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Animals, days, fence versions and the pond;                     ║
# ║  the four breakouts, hot days and the storm;                     ║
# ║  same every time; never left half-built.                         ║
# ╚══════════════════════════════════════════════════════════════════╝
"""The demo project: everything the getting-started page promises is in it."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from fencelens.constants import HP30_STORM_THRESHOLD
from fencelens.demo import build_demo_bundle, build_demo_project, layout
from fencelens.demo.herd import herd_target, is_moving
from fencelens.model.project import ProjectFile

HOT_THI = 80.0


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    path = tmp_path_factory.mktemp("demo") / "demo.fencelens"
    build_demo_project(path)
    with ProjectFile.open(path) as project:
        yield project


def daily_max(demo, column: str) -> pd.Series:
    daily = demo.load_derived(layout.SITE_NAME, "daily_measures")
    return daily.groupby(daily["day"].astype(str))[column].max()


def test_ten_animals_over_two_weeks(demo):
    start, end = demo.site_period(layout.SITE_NAME)
    assert demo.load_animals(layout.SITE_NAME)["label"].nunique() == layout.N_ANIMALS
    assert end - start > pd.Timedelta(days=layout.DAYS - 1)


def test_three_fence_versions_and_a_pond_in_the_last(demo):
    fences = demo.load_table("fences")
    rings = demo.load_table("fence_rings")
    assert len(fences) == 3
    assert (rings["kind"] == "exclusion").sum() == 1


def test_the_four_scheduled_breakouts_are_the_escape_episodes(demo):
    episodes = demo.load_derived(layout.SITE_NAME, "escape_episodes")
    expected = sorted(f"D{animal + 1:02d}" for animal, _, _ in layout.ESCAPES)
    assert sorted(episodes["label"]) == expected


def test_sound_cues_pulses_and_escape_events(demo):
    daily = demo.load_derived(layout.SITE_NAME, "daily_measures")
    assert daily["sound_cues"].sum() > daily["pulses"].sum() > 0
    assert daily["escape_events"].sum() == len(layout.ESCAPES)


def test_the_hot_spell_and_the_storm_fall_on_their_days(demo):
    thi = daily_max(demo, "thi_max")
    hot = [f"2026-06-{day + 1:02d}" for day in range(*layout.HOT_DAYS)]
    assert list(thi[thi > HOT_THI].index) == hot
    hp30 = daily_max(demo, "hp30_max")
    assert list(hp30[hp30 >= HP30_STORM_THRESHOLD].index) == ["2026-06-12"]


def test_the_demo_is_the_same_every_time():
    first, second = build_demo_bundle(), build_demo_bundle()
    pd.testing.assert_frame_equal(first.fixes, second.fixes)
    pd.testing.assert_frame_equal(first.cue_events, second.cue_events)


def test_an_interrupted_build_leaves_no_demo_behind(tmp_path):
    path = tmp_path / "demo.fencelens"

    def fail_at_derive(stage: str, _fraction: float) -> None:
        if stage == "derive":
            raise OSError("disk full")

    with pytest.raises(OSError, match="disk full"):
        build_demo_project(path, fail_at_derive)
    assert not path.exists()
    build_demo_project(path)
    assert path.exists() and not path.with_name(f"{path.name}.part").exists()


def test_the_herd_target_never_lies_in_a_forbidden_area():
    hours = np.arange(0, layout.DAYS * 24, 0.25)
    for hour in hours[~np.vectorize(is_moving)(hours)]:
        paddock = layout.active_paddock(hour)
        x, y = herd_target(hour, paddock)
        assert not paddock.is_forbidden(np.array([x]), np.array([y]))[0], hour
