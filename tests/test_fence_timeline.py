# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_fence_timeline                                 ║
# ║  « switches, returns and silence »                               ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Runs, collar sync, version splits, findings.                    ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Runs, collar sync, switch windows, versions and what the report says."""

from __future__ import annotations

import pandas as pd

from fence_data import FENCES, at, build_events
from fencelens.fences.timeline import build_fence_timeline
from fencelens.model.vocabulary import FenceStatus

PERIOD = (at(0), at(72))


def timeline(events=None, fences=FENCES, period=PERIOD):
    return build_fence_timeline(build_events() if events is None else events, fences, period)


def rows(result):
    return [
        (
            row.status,
            None if pd.isna(row.fence_name) else row.fence_name,
            None if pd.isna(row.fence_id) else int(row.fence_id),
        )
        for row in result.periods.itertuples()
    ]


def test_switch_versions_and_late_collars():
    result = timeline()
    assert rows(result) == [
        (FenceStatus.UNKNOWN, None, None),
        (FenceStatus.CLEAR, "North", 1),
        (FenceStatus.CLEAR, "North", 2),
        (FenceStatus.SWITCHING, None, None),
        (FenceStatus.CLEAR, "South", 3),
    ]
    periods = result.periods
    # The late North event of a collar still syncing makes the switch an overlap.
    assert periods["start_time"].iloc[3] == at(50) and periods["end_time"].iloc[3] == at(50.5)
    assert periods["start_time"].iloc[2] == at(30)
    assert periods["candidates"].iloc[3] == ("North", "South")
    assert periods["end_time"].iloc[-1] == at(72)
    assert periods["n_events"].sum() == len(build_events())


def test_a_version_saved_in_the_gap_narrows_the_switch():
    events = build_events()
    events = events[~((events["fence_name"] == "North") & (events["time"] > at(45)))]
    periods = timeline(events).periods
    switch = periods[periods["status"] == FenceStatus.SWITCHING].iloc[-1]
    assert (switch["start_time"], switch["end_time"]) == (at(46), at(50))
    assert periods["end_time"].iloc[2] == at(46)


def test_a_fence_can_come_back():
    events = pd.DataFrame(
        {
            "animal_id": 1,
            "time": [at(1), at(5), at(10), at(20), at(30)],
            "kind": "sound",
            "n_cues": 1,
            "fence_name": ["North", "North", "South", "South", "North"],
        }
    )
    clear = timeline(events).periods.query("status == 'clear'")
    assert clear["fence_name"].tolist() == ["North", "South", "North"]
    assert clear["fence_id"].tolist() == [1, 3, 2]


def test_before_the_first_event_the_fence_is_unknown_and_reported():
    events = build_events().assign(time=lambda f: f["time"] + pd.Timedelta(hours=20))
    events = events[events["time"] < at(72)]
    result = timeline(events, FENCES.assign(version_time=at(15)))
    assert rows(result)[:2] == [
        (FenceStatus.UNKNOWN, None, None),
        (FenceStatus.SWITCHING, None, None),
    ]
    assert result.periods["candidates"].iloc[0] == ("North", "South", "Spare")  # all saved in it
    ambiguous = next(f for f in result.findings if f.code == "ambiguous_fence_periods")
    assert ambiguous.count == 1 and ambiguous.examples[0]["hours"] == 15.0


def test_report_names_silence_late_versions_and_unused_fences():
    fences = FENCES.assign(
        version_time=FENCES["version_time"].where(FENCES["name"] != "North", at(3))
    )
    late = pd.DataFrame([(2, at(170), "sound", 1, "South")], columns=build_events().columns)
    events = pd.concat([build_events(), late], ignore_index=True)
    long = (at(0), at(172))
    codes = {f.code: f for f in timeline(events, fences, long).findings}
    assert codes["silent_fences"].examples[0]["name"] == "South"
    assert codes["version_after_events"].examples[0]["name"] == "North"
    assert codes["unused_fences"].examples == ({"name": "Spare", "versions": 1},)


def test_without_fence_names_the_whole_period_is_unknown():
    events = build_events().assign(fence_name=None)
    result = timeline(events)
    assert rows(result) == [(FenceStatus.UNKNOWN, None, None)]
    assert {f.code for f in result.findings} >= {"ambiguous_fence_periods", "unused_fences"}


def test_fences_without_a_polygon_are_reported():
    result = timeline(fences=FENCES[FENCES["name"] != "South"])
    finding = next(f for f in result.findings if f.code == "fences_without_polygon")
    assert finding.examples == ({"name": "South", "events": 3},)
    assert result.periods["fence_id"].isna().sum() == 3  # two switches and South


def test_the_last_fence_is_held_three_days_then_unknown():
    periods = timeline(period=(at(0), at(72 + 24 * 5))).periods
    last_clear, tail = periods.iloc[-2], periods.iloc[-1]
    assert (last_clear["status"], last_clear["end_time"]) == (FenceStatus.CLEAR, at(70 + 72))
    assert (tail["status"], tail["candidates"]) == (FenceStatus.UNKNOWN, ("South",))


def test_the_earliest_save_of_the_new_fence_bounds_the_switch():
    events = build_events()
    events = events[~((events["fence_name"] == "North") & (events["time"] > at(45)))]
    fences = pd.concat([FENCES, pd.DataFrame([(5, "South", at(48))], columns=FENCES.columns)])
    switch = timeline(events, fences).periods.query("status == 'switching'").iloc[-1]
    assert (switch["start_time"], switch["end_time"]) == (at(46), at(50))


def test_versions_saved_together_resolve_by_id():
    twins = pd.concat([FENCES, pd.DataFrame([(0, "North", at(30))], columns=FENCES.columns)])
    clear = timeline(fences=twins.sample(frac=1, random_state=1)).periods.query("status == 'clear'")
    assert clear["fence_id"].tolist() == [1, 2, 3]


def test_periods_end_with_the_positions():
    result = timeline(period=(at(0), at(55)))
    assert result.periods["end_time"].max() == at(55)
    assert result.periods["n_events"].sum() == 7  # the South events at 60 h and 70 h are later


def test_a_period_without_length_still_has_one_row():
    for events in (build_events(), build_events().iloc[:0]):
        periods = timeline(events, period=(at(30), at(30))).periods
        assert len(periods) == 1 and periods["start_time"].iloc[0] == at(30)
