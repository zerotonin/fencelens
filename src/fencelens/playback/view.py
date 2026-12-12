# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — playback.view                                       ║
# ║  « one step, one frame »                                         ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  A site on time steps x animals: positions                       ║
# ║  placed against the fence active then, cues,                     ║
# ║  weather and space weather.                                      ║
# ╚══════════════════════════════════════════════════════════════════╝
"""One site on a grid of time steps × animals, ready to play back.

The step is the site's usual fix interval (1 or 2 min in practice). Each
cell holds the animal's last position in that step, placed against the
fence version active at its time, and the cues it received. Weather is
combined per variable and hour (primary source first), space weather is
held for the interval it labels.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property

import numpy as np
import pandas as pd

from fencelens.constants import PLAY_HOLD_MINUTES, SECONDS_PER_MINUTE, TIMELINE_BIN
from fencelens.fences.geometry import FenceShape, LocalProjection
from fencelens.fences.positions import attach_shapes, build_shapes, place_fixes
from fencelens.measures.calendar import HOUR, find_local_days
from fencelens.measures.weather import combine_hourly
from fencelens.model.derived import SiteInputs
from fencelens.model.site import SiteInfo
from fencelens.model.vocabulary import CueKind
from fencelens.playback.hours import summarise_bins
from fencelens.weather.thi import compute_thi_adjusted, compute_thi_nrc

# Place code of a cell without any position (the others are fences.geometry.Place).
NO_FIX = -2
# How long a space-weather value holds after the time it labels (end exclusive).
JUST_BEFORE = pd.Timedelta(microseconds=1)
SPACE_WEATHER_HOLD = {
    "hp30": pd.Timedelta(minutes=30),
    "ap30": pd.Timedelta(minutes=30),
    "kp": pd.Timedelta(hours=3),
}


@dataclass(frozen=True)
class StoredResults:
    """What the derive step stored for the site, and its animals."""

    periods: pd.DataFrame
    daily: pd.DataFrame
    episodes: pd.DataFrame
    animals: pd.DataFrame


@dataclass(frozen=True)
class SiteView:
    """A site on ``steps`` (UTC) × animals; arrays are indexed [step, animal].

    ``hours`` holds positions, distance walked and positions outside per
    animal and ``TIMELINE_BIN`` (:func:`fencelens.playback.hours.summarise_bins`),
    from every position, not only the last one per step.
    """

    site: SiteInfo
    steps: pd.DatetimeIndex
    animal_ids: tuple[int, ...]
    labels: tuple[str, ...]
    collars: tuple[str, ...]
    projection: LocalProjection
    x_m: np.ndarray
    y_m: np.ndarray
    place: np.ndarray
    depth_m: np.ndarray
    fix_step: np.ndarray
    cues: dict[str, np.ndarray]
    cue_totals: dict[str, np.ndarray]
    periods: pd.DataFrame
    period_of_step: np.ndarray
    shapes: dict[int, FenceShape]
    weather: pd.DataFrame
    space_weather: pd.DataFrame
    day_start_of_step: np.ndarray
    hours: pd.DataFrame
    stored: StoredResults

    @property
    def n_steps(self) -> int:
        return len(self.steps)

    @property
    def n_animals(self) -> int:
        return len(self.animal_ids)

    @property
    def step(self) -> pd.Timedelta:
        return compute_step(self.steps)

    @property
    def hold_steps(self) -> int:
        """Steps an animal stays at its last position (``PLAY_HOLD_MINUTES``)."""
        return round(pd.Timedelta(minutes=PLAY_HOLD_MINUTES) / self.step)

    @cached_property
    def day_starts(self) -> np.ndarray:
        """First step of each local day of the recording, in order (computed once)."""
        return np.unique(self.day_start_of_step)

    @property
    def bin_origin(self) -> pd.Timestamp:
        return compute_bin_origin(self.steps, self.site)

    @property
    def has_weather(self) -> bool:
        return bool(self.weather.notna().any().any())

    @property
    def has_space_weather(self) -> bool:
        return bool(self.space_weather["hp30"].notna().any())

    @property
    def has_fences(self) -> bool:
        return bool(self.shapes)

    def step_of(self, time: pd.Timestamp) -> int:
        """Index of the step holding ``time``, clipped to the site's period.

        Compared in nanoseconds: a clicked time has sub-second digits that the
        steps' coarser unit cannot hold.
        """
        steps = self.steps.as_unit("ns")
        k = int(steps.searchsorted(time.as_unit("ns"), side="right")) - 1
        return min(max(k, 0), self.n_steps - 1)


def build_site_view(inputs: SiteInputs, stored: StoredResults) -> SiteView:
    """Grids, placements and weather of one site from its inputs and derived results."""
    fixes = inputs.fixes.dropna(subset=["lat", "lon"]).sort_values(["animal_id", "time"])
    steps = build_steps(fixes, inputs.events["time"])
    animals = stored.animals.set_index("animal_id").loc[sorted(fixes["animal_id"].unique())]
    projection = LocalProjection.around(fixes)
    shapes = build_shapes(inputs.rings, projection)
    placed = place_fixes(fixes, attach_shapes(stored.periods, shapes), projection)
    grid = Grid(steps, animals.index, projection)
    positions = grid.scatter_positions(placed)
    return SiteView(
        site=inputs.site,
        steps=steps,
        animal_ids=tuple(int(a) for a in animals.index),
        labels=tuple(animals["label"].astype(str)),
        collars=tuple(animals["collar_id"].fillna("").astype(str)),
        projection=projection,
        **positions,
        fix_step=find_last_fix_steps(positions["place"]),
        **build_cue_cubes(grid.count_cues(inputs.events)),
        periods=stored.periods,
        period_of_step=find_period_of_steps(stored.periods, steps),
        shapes=shapes,
        weather=build_hourly_weather(inputs.weather),
        space_weather=hold_space_weather(inputs.space_weather, steps),
        day_start_of_step=find_day_starts(steps, inputs.site.time_zone),
        hours=summarise_bins(placed, TIMELINE_BIN, compute_bin_origin(steps, inputs.site)),
        stored=stored,
    )


def compute_bin_origin(steps: pd.DatetimeIndex, site: SiteInfo) -> pd.Timestamp:
    """A UTC time on a local full hour of the site, for hourly bins.

    Bins counted from it start on local hours, so a local day is whole hours
    even half an hour off UTC (Adelaide, Kolkata). Clock changes move by whole
    hours and keep this; a zone changing by half an hour (Lord Howe) does not.
    """
    offset = steps[0].tz_convert(site.time_zone).utcoffset()
    return pd.Timestamp(0, tz="UTC") - offset


def build_steps(fixes: pd.DataFrame, event_times: pd.Series) -> pd.DatetimeIndex:
    """Steps of the animals' usual fix interval (whole minutes), first to last fix or cue.

    Cues before the first or after the last position still get a step, so
    the running totals match the stored daily measures. ``fixes`` must be
    sorted by animal and time.
    """
    gaps = fixes["time"].diff().where(fixes["animal_id"].eq(fixes["animal_id"].shift()))
    interval = gaps.dt.total_seconds().median()
    minutes = max(1, round(interval / SECONDS_PER_MINUTE)) if pd.notna(interval) else 1
    times = pd.concat([fixes["time"], event_times])
    start = times.min().floor(f"{minutes}min")
    return pd.date_range(start, times.max(), freq=f"{minutes}min")


@dataclass(frozen=True)
class Grid:
    """Scatters long tables onto steps × animals."""

    steps: pd.DatetimeIndex
    animal_ids: pd.Index
    projection: LocalProjection

    def locate(self, frame: pd.DataFrame) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Row, column and a mask of the rows inside the grid."""
        row = self.steps.searchsorted(frame["time"], side="right") - 1
        col = self.animal_ids.get_indexer(frame["animal_id"])
        end = self.steps[-1] + compute_step(self.steps)
        is_inside = (row >= 0) & (col >= 0) & (frame["time"] < end).to_numpy()
        return row, col, is_inside

    def scatter_positions(self, placed: pd.DataFrame) -> dict[str, np.ndarray]:
        """Last position per step: local metres, place and depth."""
        row, col, ok = self.locate(placed)
        shape = (len(self.steps), len(self.animal_ids))
        cubes = {
            "x_m": np.full(shape, np.nan, dtype=np.float32),
            "y_m": np.full(shape, np.nan, dtype=np.float32),
            "place": np.full(shape, NO_FIX, dtype=np.int8),
            "depth_m": np.full(shape, np.nan, dtype=np.float32),
        }
        x, y = self.projection.to_metres(placed["lat"], placed["lon"])
        values = {"x_m": x, "y_m": y, "place": placed["place"], "depth_m": placed["depth_m"]}
        for name, cube in cubes.items():
            cube[row[ok], col[ok]] = np.asarray(values[name])[ok]
        return cubes

    def count_cues(self, events: pd.DataFrame) -> dict[str, np.ndarray]:
        """Cues per step and animal for every kind (``n_cues`` summed)."""
        row, col, ok = self.locate(events)
        cubes = {}
        for kind in CueKind:
            cube = np.zeros((len(self.steps), len(self.animal_ids)), dtype=np.float32)
            is_kind = ok & (events["kind"] == kind).to_numpy()
            np.add.at(cube, (row[is_kind], col[is_kind]), events["n_cues"].to_numpy()[is_kind])
            cubes[kind.value] = cube
        return cubes


def compute_step(steps: pd.DatetimeIndex) -> pd.Timedelta:
    """Length of one step (one minute for a single step)."""
    return steps[1] - steps[0] if len(steps) > 1 else pd.Timedelta(minutes=1)


def find_last_fix_steps(place: np.ndarray) -> np.ndarray:
    """Per step and animal, the last step at or before it with a position (-1: none yet)."""
    steps = np.arange(len(place), dtype=np.int32)[:, None]
    return np.maximum.accumulate(np.where(place != NO_FIX, steps, -1), axis=0)


def build_cue_cubes(cues: dict[str, np.ndarray]) -> dict[str, dict[str, np.ndarray]]:
    """Cues per step and their running totals (for "today" and "so far")."""
    totals = {kind: np.cumsum(cube, axis=0, dtype=np.float64) for kind, cube in cues.items()}
    return {"cues": cues, "cue_totals": totals}


def find_period_of_steps(periods: pd.DataFrame, steps: pd.DatetimeIndex) -> np.ndarray:
    """Row of ``periods`` in force at each step (-1 before the first)."""
    starts = pd.DatetimeIndex(periods["start_time"])
    return starts.searchsorted(steps, side="right") - 1


def find_day_starts(steps: pd.DatetimeIndex, zone: str) -> np.ndarray:
    """Index of the first step of each step's local day."""
    days = find_local_days(pd.Series(steps), zone).to_numpy()
    is_first = np.r_[True, days[1:] != days[:-1]]
    return np.maximum.accumulate(np.where(is_first, np.arange(len(steps)), 0))


def build_hourly_weather(sources: tuple[pd.DataFrame, ...]) -> pd.DataFrame:
    """Combined hourly weather indexed by the hour's start, with NRC and adjusted THI."""
    hourly = combine_hourly(sources)
    hourly.index = hourly.index - HOUR
    return hourly.assign(
        thi=compute_thi_nrc(hourly["air_temp"], hourly["rel_humidity"]),
        thi_adjusted=compute_thi_adjusted(hourly),
    )


def hold_space_weather(space_weather: pd.DataFrame, steps: pd.DatetimeIndex) -> pd.DataFrame:
    """Hp30, ap30 and Kp at each step, each held for the interval it labels."""
    frame = space_weather.set_index("time").sort_index()
    held = {}
    for name, hold in SPACE_WEATHER_HOLD.items():
        values = frame[name].dropna() if name in frame else pd.Series(dtype=float)
        values = values[~values.index.duplicated(keep="last")]
        held[name] = (
            values.reindex(steps, method="ffill", tolerance=hold - JUST_BEFORE)
            if len(values)
            else pd.Series(np.nan, index=steps)
        )
    return pd.DataFrame(held, index=steps)
