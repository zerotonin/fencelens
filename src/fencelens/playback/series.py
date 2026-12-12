# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — playback.series                                     ║
# ║  « what the herd does now and all along »                        ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Herd snapshot, cues today, trails, footprint,                   ║
# ║  timeline series and shaded stretches.                           ║
# ╚══════════════════════════════════════════════════════════════════╝
"""What the dashboard shows at one step, and the series behind its timeline."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from fencelens.constants import HP30_STORM_THRESHOLD, MAX_FIX_GAP_MINUTES, METRES_PER_KM
from fencelens.fences.geometry import Place
from fencelens.measures.daily import compute_success_ratio
from fencelens.model.vocabulary import CueKind, FenceStatus
from fencelens.playback.view import NO_FIX, SiteView

TIMELINE_WEATHER = ("air_temp", "thi", "precipitation")
PLACE_NAMES = {"NO_FIX": NO_FIX} | {place.name: int(place) for place in Place}
# The map's footprint and first view leave out the outer 1 %: collars switched on
# at the office or in transport would otherwise zoom the map out to many km.
FOOTPRINT_PERCENTILES = (1.0, 99.0)
FOOTPRINT_MAX_BINS = 1000
Run = tuple[pd.Timestamp, pd.Timestamp]


@dataclass(frozen=True)
class Positions:
    """Where each animal is shown at one step: its last position within the hold time.

    ``age_steps`` is 0 for a position in this step, NaN for an animal not shown.
    """

    x: np.ndarray
    y: np.ndarray
    place: np.ndarray
    depth_m: np.ndarray
    age_steps: np.ndarray

    @property
    def is_shown(self) -> np.ndarray:
        return np.isfinite(self.age_steps)


def compute_positions(view: SiteView, k: int) -> Positions:
    last = view.fix_step[k]
    age = k - last
    is_shown = (last >= 0) & (age <= view.hold_steps)
    rows, cols = np.where(is_shown, last, 0), np.arange(view.n_animals)
    return Positions(
        x=np.where(is_shown, view.x_m[rows, cols], np.nan),
        y=np.where(is_shown, view.y_m[rows, cols], np.nan),
        place=np.where(is_shown, view.place[rows, cols], NO_FIX),
        depth_m=np.where(is_shown, view.depth_m[rows, cols], np.nan),
        age_steps=np.where(is_shown, age, np.nan),
    )


@dataclass(frozen=True)
class HerdSnapshot:
    """The herd at one step, from the positions shown."""

    centroid_x: float
    centroid_y: float
    n_positions: int
    n_shown: int
    distance_to_centroid: np.ndarray
    mean_distance_m: float


def compute_herd_snapshot(view: SiteView, k: int) -> HerdSnapshot:
    """``n_positions`` counts positions sent in this very step; ``n_shown`` adds the
    held ones, and the centre and distances use all shown (as on the map)."""
    shown = compute_positions(view, k)
    n_fresh = int((shown.age_steps == 0).sum())
    n_shown = int(shown.is_shown.sum())
    if not n_shown:
        nan = np.full(view.n_animals, np.nan)
        return HerdSnapshot(np.nan, np.nan, n_fresh, 0, nan, np.nan)
    cx, cy = float(np.nanmean(shown.x)), float(np.nanmean(shown.y))
    distance = np.hypot(shown.x - cx, shown.y - cy)
    return HerdSnapshot(cx, cy, n_fresh, n_shown, distance, float(np.nanmean(distance)))


@dataclass(frozen=True)
class CueCounts:
    """Cues per animal (arrays over animals) and the success ratio."""

    sound: np.ndarray
    pulse: np.ndarray
    escape: np.ndarray
    success_ratio: np.ndarray


def compute_cues_today(view: SiteView, k: int) -> CueCounts:
    """Cues since local midnight, up to and including step ``k``."""
    start = view.day_start_of_step[k]
    return count_cues_between(view, start - 1, k)


def compute_cues_so_far(view: SiteView, k: int) -> CueCounts:
    return count_cues_between(view, -1, k)


def count_cues_between(view: SiteView, before: int, k: int) -> CueCounts:
    """Cues after step ``before`` up to step ``k`` (``before`` = -1: from the start)."""
    counts = {
        kind: view.cue_totals[kind][k] - (view.cue_totals[kind][before] if before >= 0 else 0.0)
        for kind in CueKind
    }
    ratio = compute_success_ratio(
        pd.Series(counts[CueKind.SOUND]), pd.Series(counts[CueKind.PULSE])
    )
    return CueCounts(
        counts[CueKind.SOUND], counts[CueKind.PULSE], counts[CueKind.ESCAPE], ratio.to_numpy()
    )


def compute_trails(view: SiteView, k: int, n_steps: int) -> tuple[np.ndarray, np.ndarray]:
    """Each animal's positions of the last ``n_steps`` as one NaN-separated polyline."""
    if n_steps <= 0:
        return np.empty(0), np.empty(0)
    window = slice(max(0, k - n_steps), k + 1)
    xs, ys = [], []
    for a in range(view.n_animals):
        x, y = view.x_m[window, a], view.y_m[window, a]
        has_position = np.isfinite(x)
        xs += [x[has_position], [np.nan]]
        ys += [y[has_position], [np.nan]]
    return np.concatenate(xs), np.concatenate(ys)


def compute_footprint(view: SiteView, bin_m: float) -> tuple[np.ndarray, tuple[float, ...]]:
    """Positions per square of ``bin_m`` or more: (counts[y, x], (x0, x1, y0, y1)).

    Covers the central 98 % of positions; squares grow so that neither side
    has more than ``FOOTPRINT_MAX_BINS``.
    """
    x, y = view.x_m.ravel(), view.y_m.ravel()
    has_position = np.isfinite(x)
    x, y = x[has_position], y[has_position]
    if not len(x):
        return np.zeros((1, 1)), (0.0, bin_m, 0.0, bin_m)
    x_bounds = np.percentile(x, FOOTPRINT_PERCENTILES)
    y_bounds = np.percentile(y, FOOTPRINT_PERCENTILES)
    span = max(np.ptp(x_bounds), np.ptp(y_bounds))
    bin_m = max(bin_m, float(span) / FOOTPRINT_MAX_BINS)
    x_edges = build_bin_edges(x_bounds, bin_m)
    y_edges = build_bin_edges(y_bounds, bin_m)
    counts, _, _ = np.histogram2d(y, x, bins=(y_edges, x_edges))
    return counts, (x_edges[0], x_edges[-1], y_edges[0], y_edges[-1])


def build_bin_edges(bounds: np.ndarray, bin_m: float) -> np.ndarray:
    """At least one bin, even when every position sits on the same spot."""
    lo, hi = float(bounds[0]), float(bounds[1])
    n_bins = max(1, int(np.ceil((hi - lo) / bin_m)))
    return lo + bin_m * np.arange(n_bins + 1)


def build_timeline_series(view: SiteView, rule: str) -> pd.DataFrame:
    """Per bin: herd cues, share of expected positions, distance walked, share outside,
    weather and the highest Hp30.

    ``rule`` must be ``TIMELINE_BIN`` or a multiple of it (``view.hours`` is
    binned at ``TIMELINE_BIN``).
    """
    herd = pd.DataFrame(
        {kind.value: view.cues[kind].sum(axis=1) for kind in CueKind}
        | {"positions": (view.place != NO_FIX).sum(axis=1)},
        index=view.steps,
    )
    origin = view.bin_origin
    binned = herd.resample(rule, origin=origin).sum()
    expected = pd.Series(view.n_animals, index=view.steps).resample(rule, origin=origin).sum()
    binned["position_share"] = binned.pop("positions") / expected
    binned = binned.join(summarise_herd_bins(view.hours, rule, origin))
    weather = view.weather.reindex(columns=list(TIMELINE_WEATHER))
    binned = binned.join(weather.resample(rule, origin=origin).mean())
    return binned.join(view.space_weather["hp30"].resample(rule, origin=origin).max())


def summarise_herd_bins(hours: pd.DataFrame, rule: str, origin: pd.Timestamp) -> pd.DataFrame:
    """Per bin: metres walked per animal with a position, and the share of placed
    positions outside the fence. A bin without positions has no row here; the
    join in :func:`build_timeline_series` makes it NaN."""
    per_animal = hours.groupby(
        [pd.Grouper(level="bin", freq=rule, origin=origin), pd.Grouper(level="animal_id")]
    ).sum()
    herd = per_animal.groupby(level="bin").sum()
    n_animals = (per_animal["n_fixes"] > 0).groupby(level="bin").sum()
    return pd.DataFrame(
        {
            "distance_m": (herd["distance_km"] * METRES_PER_KM / n_animals).where(n_animals > 0),
            "share_outside": (herd["n_outside"] / herd["n_placed"]).where(herd["n_placed"] > 0),
        }
    )


def find_flag_runs(flags: np.ndarray, steps: pd.DatetimeIndex) -> list[Run]:
    """(start, end) of each run of True steps; the end is exclusive."""
    padded = np.concatenate([[False], np.asarray(flags, dtype=bool), [False]])
    edges = np.flatnonzero(np.diff(padded.astype(np.int8)))
    step = steps[1] - steps[0] if len(steps) > 1 else pd.Timedelta(minutes=1)
    return [(steps[s], steps[e - 1] + step) for s, e in zip(edges[::2], edges[1::2], strict=True)]


def find_storm_runs(view: SiteView) -> list[Run]:
    """Times of reduced GNSS precision (Hp30 at or above the storm threshold)."""
    return find_flag_runs(view.space_weather["hp30"].ge(HP30_STORM_THRESHOLD), view.steps)


def find_silent_runs(view: SiteView) -> list[Run]:
    """Times longer than ``MAX_FIX_GAP_MINUTES`` in which no animal sent a position."""
    is_silent = (view.place == NO_FIX).all(axis=1)
    long_enough = pd.Timedelta(minutes=MAX_FIX_GAP_MINUTES)
    return [(a, b) for a, b in find_flag_runs(is_silent, view.steps) if b - a > long_enough]


def find_uncertain_periods(view: SiteView) -> pd.DataFrame:
    """Fence periods whose fence is not known for sure (switch windows, unknown)."""
    return view.periods[view.periods["status"] != FenceStatus.CLEAR]


def locate_steps(view: SiteView, times: pd.Series) -> np.ndarray:
    """Step of each time, for rows of the stored tables (-1 before the first step).

    Unlike :meth:`SiteView.step_of` nothing is clipped: a time before the
    recording is not moved to its first step. Compare the result with ``k``
    for "up to now", and with ``view.day_start_of_step[k]`` for "today".
    """
    return view.steps.searchsorted(pd.DatetimeIndex(times), side="right") - 1


def find_next_cue(view: SiteView, k: int, direction: int) -> int | None:
    """Next step after (``direction`` 1) or before (-1) ``k`` with any cue, or None."""
    has_cue = sum(view.cues[kind].sum(axis=1) for kind in CueKind) > 0
    steps = np.flatnonzero(has_cue)
    if direction > 0:
        later = steps[steps > k]
        return int(later[0]) if len(later) else None
    earlier = steps[steps < k]
    return int(earlier[-1]) if len(earlier) else None


def build_step_table(view: SiteView, k: int) -> pd.DataFrame:
    """The herd at step ``k`` as a table: what the map and herd table show, for export."""
    shown = compute_positions(view, k)
    lat, lon = view.projection.to_degrees(shown.x, shown.y)
    today = compute_cues_today(view, k)
    herd = compute_herd_snapshot(view, k)
    step_minutes = view.step / pd.Timedelta(minutes=1)
    places = {code: name.lower() for name, code in PLACE_NAMES.items()}
    return pd.DataFrame(
        {
            "label": view.labels,
            "time_utc": view.steps[k].isoformat(),
            "lat": lat,
            "lon": lon,
            "fix_age_min": shown.age_steps * step_minutes,
            "place": [places[int(code)] for code in shown.place],
            "depth_m": shown.depth_m,
            "distance_to_centroid_m": herd.distance_to_centroid,
            "sound_cues_today": today.sound,
            "pulses_today": today.pulse,
            "success_ratio_today": today.success_ratio,
        }
    )
