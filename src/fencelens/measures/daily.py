# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — measures.daily                                      ║
# ║  « one row per animal and day »                                  ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Positions, coverage, distance walked, cues,                     ║
# ║  success ratio, escapes and fence state.                         ║
# ╚══════════════════════════════════════════════════════════════════╝
"""One row per animal and local day, from its first to its last day with a position.

Counts on a day without a single position are missing, not zero: a dead
collar must not look like a quiet animal. Likewise escape episodes are
missing on a day without a placed position (no fence known, or no polygon).
Distance walked sums the steps between consecutive positions, leaving out
steps across gaps longer than ``MAX_FIX_GAP_MINUTES`` and steps faster than
``MAX_ANIMAL_SPEED_M_S`` (GNSS jumps); with collar GNSS noise it grows with
the fix rate, so compare it within a site, not across sites with different
fix intervals.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from fencelens.constants import (
    COVERAGE_BIN_MINUTES,
    MAX_ANIMAL_SPEED_M_S,
    MAX_FIX_GAP_MINUTES,
    METRES_PER_KM,
    MINUTES_PER_HOUR,
    SECONDS_PER_MINUTE,
)
from fencelens.fences.geometry import Place
from fencelens.fences.positions import FORBIDDEN
from fencelens.geo import compute_step_km
from fencelens.measures.calendar import (
    compute_day_hours,
    compute_day_starts,
    find_local_days,
    format_days,
    list_local_days,
)
from fencelens.model.derived import DAILY_COLUMNS
from fencelens.model.vocabulary import CueKind

EVENT_COLUMNS = {
    CueKind.SOUND: "sound_cues",
    CueKind.PULSE: "pulses",
    CueKind.ESCAPE: "escape_events",
}
# Missing, not zero, on days without a position.
NEEDS_POSITIONS = ("distance_km", *EVENT_COLUMNS.values(), "escape_episodes")


@dataclass(frozen=True)
class DailyInputs:
    """What the daily table is built from (all times UTC).

    Attributes:
        placed:       Positions with ``fence_name``, ``place`` and ``depth_m``.
        events:       animal_id, time, kind, n_cues.
        episodes:     Escape episodes.
        weather_days: Daily weather and space weather by local day.
        zone:         Time zone of the site.
    """

    placed: pd.DataFrame
    events: pd.DataFrame
    episodes: pd.DataFrame
    weather_days: pd.DataFrame
    zone: str


def build_daily_table(inputs: DailyInputs) -> pd.DataFrame:
    """The daily table (``animal_id``, ``day`` and ``DAILY_COLUMNS``)."""
    placed = inputs.placed.sort_values(["animal_id", "time"], ignore_index=True)
    placed = placed.assign(day=find_local_days(placed["time"], inputs.zone))
    events = inputs.events.assign(day=find_local_days(inputs.events["time"], inputs.zone))
    starts = inputs.episodes["start_time"]
    episodes = inputs.episodes.assign(day=find_local_days(starts, inputs.zone))
    table = (
        list_animal_days(placed)
        .join(summarise_positions(placed, inputs.zone))
        .join(count_events(events))
        .join(episodes.groupby(["animal_id", "day"]).size().rename("escape_episodes"))
    )
    has_positions = table["n_fixes"].fillna(0) > 0
    table["n_fixes"] = table["n_fixes"].fillna(0).astype(int)
    table["fix_coverage"] = table["fix_coverage"].fillna(0.0)
    table[list(NEEDS_POSITIONS)] = table[list(NEEDS_POSITIONS)].fillna(0.0).where(has_positions)
    has_placed = table["share_outside"].notna()
    table["escape_episodes"] = table["escape_episodes"].where(has_placed)
    table["success_ratio"] = compute_success_ratio(table["sound_cues"], table["pulses"])
    table = table.join(inputs.weather_days, on="day")
    table = table.reset_index()
    table["day"] = format_days(table["day"])
    return table.reindex(columns=["animal_id", "day", *DAILY_COLUMNS])


def compute_success_ratio(sound: pd.Series, pulses: pd.Series) -> pd.Series:
    """Share of sound cues not followed by a pulse; NaN without sound cues."""
    return ((sound - pulses) / sound).where(sound > 0)


def list_animal_days(placed: pd.DataFrame) -> pd.DataFrame:
    """Every local day of each animal from its first to its last position."""
    spans = placed.groupby("animal_id")["day"].agg(["min", "max"])
    index = [
        (animal, day)
        for animal, span in spans.iterrows()
        for day in list_local_days(span["min"], span["max"])
    ]
    return pd.DataFrame(index=pd.MultiIndex.from_tuples(index, names=["animal_id", "day"]))


def summarise_positions(placed: pd.DataFrame, zone: str) -> pd.DataFrame:
    """Positions, coverage, distance walked, share outside and fence state per animal and day."""
    keys = [placed["animal_id"], placed["day"]]
    grouped = placed.groupby(keys)
    is_out = find_outside(placed)
    return pd.DataFrame(
        {
            "n_fixes": grouped.size(),
            "fix_coverage": compute_coverage(placed, zone),
            "distance_km": compute_steps(placed).groupby(keys).sum(),
            "share_outside": is_out.groupby(keys).mean(),
            "share_fence_unknown": placed["fence_name"].isna().astype(float).groupby(keys).mean(),
            "fence_names": join_fence_names(placed),
        }
    )


def find_outside(placed: pd.DataFrame) -> pd.Series:
    """1.0 for a position outside its fence or in an exclusion zone, 0.0 inside,
    NaN where no fence is known (it counts neither way)."""
    has_place = placed["place"] != Place.NO_FENCE
    return placed["place"].isin(FORBIDDEN).astype(float).where(has_place)


def compute_coverage(placed: pd.DataFrame, zone: str) -> pd.Series:
    """Share of the day's ``COVERAGE_BIN_MINUTES`` slots with a fix, from local midnight."""
    days = pd.Series(placed["day"].unique())
    starts = pd.Series(compute_day_starts(days, zone).to_numpy(), index=days)
    since_midnight = placed["time"] - placed["day"].map(starts)
    slot = since_midnight // pd.Timedelta(minutes=COVERAGE_BIN_MINUTES)
    covered = slot.groupby([placed["animal_id"], placed["day"]]).nunique()
    day_of_row = pd.Series(covered.index.get_level_values("day"))
    slots_per_day = np.ceil(
        compute_day_hours(day_of_row, zone).to_numpy() * MINUTES_PER_HOUR / COVERAGE_BIN_MINUTES
    )
    return covered / slots_per_day


def compute_steps(placed: pd.DataFrame) -> pd.Series:
    """Step length in km to each position from the animal's previous one.

    0 across gaps and for steps too fast for an animal (GNSS jumps).
    """
    steps = pd.Series(compute_step_km(placed["lat"], placed["lon"]), index=placed.index)
    seconds = placed["time"].diff().dt.total_seconds()
    is_step = (
        placed["animal_id"].eq(placed["animal_id"].shift())
        & (seconds <= MAX_FIX_GAP_MINUTES * SECONDS_PER_MINUTE)
        & (steps * METRES_PER_KM <= MAX_ANIMAL_SPEED_M_S * seconds)
    )
    return steps.where(is_step, 0.0)


def join_fence_names(placed: pd.DataFrame) -> pd.Series:
    """Names of the fences active at the animal's positions that day, in order."""
    seen = placed.dropna(subset=["fence_name"]).drop_duplicates(["animal_id", "day", "fence_name"])
    return seen.groupby(["animal_id", "day"])["fence_name"].agg("; ".join)


def count_events(events: pd.DataFrame) -> pd.DataFrame:
    """Cues per kind, animal and day (``n_cues`` summed)."""
    if events.empty:
        index = pd.MultiIndex.from_arrays([[], []], names=["animal_id", "day"])
        return pd.DataFrame(index=index, columns=list(EVENT_COLUMNS.values()), dtype=np.float64)
    counts = events.pivot_table(
        index=["animal_id", "day"], columns="kind", values="n_cues", aggfunc="sum", fill_value=0
    )
    counts = counts.reindex(columns=[kind.value for kind in EVENT_COLUMNS], fill_value=0)
    return counts.rename(columns={kind.value: name for kind, name in EVENT_COLUMNS.items()}).astype(
        np.float64
    )
