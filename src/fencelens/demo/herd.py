# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — demo.herd                                           ║
# ║  « graze, rest, meet the fence, break out »                      ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Ten animals that follow a wandering herd,                       ║
# ║  get sound cues and pulses at the fence and                      ║
# ║  break out on schedule, with collar events.                      ║
# ╚══════════════════════════════════════════════════════════════════╝
"""A herd that grazes by day, rests at night, meets the fence and sometimes breaks out.

Each animal follows a slowly wandering herd target. When a step would
cross into a forbidden area, the collar plays a sound cue; most animals
turn, the others get a pulse and then turn. The scheduled escapes in
``layout.ESCAPES`` walk well outside instead, with sound, pulse and the
collar's escape event, and come back later.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from fencelens.demo import layout
from fencelens.demo.layout import Paddock, active_paddock

STEP_HOURS = layout.STEP_MINUTES / 60.0
GRAZING_STEP_M = 7.0
RESTING_STEP_M = 0.8
MOVING_STEP_M = 20.0
ESCAPE_DEPTH_M = 30.0
ESCAPE_STEP_M = 15.0
TURN_AT_SOUND = 0.8
GNSS_ERROR_M = 1.5
STORM_GNSS_ERROR_M = 6.0
DAY_HOURS_LOCAL = (5.0, 21.0)
# The collar's events after a crossing: (kind, seconds later).
ESCAPE_CUES = (("sound", 0), ("pulse", 20), ("escape", 120))


@dataclass
class HerdWalk:
    """Positions and collar events of the whole herd, one time step after another."""

    rng: np.random.Generator
    xy: np.ndarray = field(init=False)
    heading: np.ndarray = field(init=False)
    fixes: list[tuple[int, float, float, float]] = field(default_factory=list)
    events: list[tuple[int, float, str, str, float, float]] = field(default_factory=list)

    def __post_init__(self) -> None:
        x0, y0, x1, y1 = layout.PADDOCKS[0].border
        n = layout.N_ANIMALS
        self.xy = np.column_stack(
            [self.rng.uniform(x0 + 60, x1 - 60, n), self.rng.uniform(y0 + 40, y1 - 40, n)]
        )
        self.heading = self.rng.uniform(0, 2 * np.pi, n)

    def run(self) -> None:
        for k in range(int(layout.DAYS * 24 / STEP_HOURS)):
            self.step(k * STEP_HOURS)

    def step(self, hour: float) -> None:
        proposed = self.propose(hour, active_paddock(hour))
        if not is_moving(hour):
            self.meet_fence(hour, proposed)
        self.xy = proposed
        self.record_fixes(hour)

    def propose(self, hour: float, paddock: Paddock) -> np.ndarray:
        """Where each animal would be one step later, ignoring the fence."""
        target = np.tile(herd_target(hour, paddock), (layout.N_ANIMALS, 1))
        escaping = sorted(find_escaping(hour))
        for animal in escaping:
            target[animal] = escape_target(self.xy[animal], paddock)
        pull = np.arctan2(target[:, 1] - self.xy[:, 1], target[:, 0] - self.xy[:, 0])
        turn = np.angle(np.exp(1j * (pull - self.heading)))
        self.heading += 0.3 * turn + self.rng.normal(0, 0.6, layout.N_ANIMALS)
        self.heading[escaping] = pull[escaping]  # a breakout is a straight dash
        length = step_length(hour) * self.rng.uniform(0.4, 1.3, layout.N_ANIMALS)
        # Escapers stride out, and walk back just as briskly once outside.
        outside = paddock.is_forbidden(self.xy[:, 0], self.xy[:, 1])
        length[outside] = ESCAPE_STEP_M
        length[escaping] = ESCAPE_STEP_M
        return (
            self.xy
            + np.column_stack([np.cos(self.heading), np.sin(self.heading)]) * length[:, None]
        )

    def meet_fence(self, hour: float, proposed: np.ndarray) -> None:
        """Cue every animal that would cross into a forbidden area; most turn back."""
        paddock = active_paddock(hour)
        escaping = find_escaping(hour)
        was_out = paddock.is_forbidden(self.xy[:, 0], self.xy[:, 1])
        crosses = paddock.is_forbidden(proposed[:, 0], proposed[:, 1]) & ~was_out
        for animal in np.flatnonzero(crosses):
            x, y = proposed[animal]
            if animal in escaping:
                for kind, seconds in ESCAPE_CUES:
                    self.events.append((animal, hour + seconds / 3600, kind, paddock.name, x, y))
                continue
            self.events.append((animal, hour, "sound", paddock.name, x, y))
            if self.rng.random() > TURN_AT_SOUND:
                self.events.append((animal, hour + 20 / 3600, "pulse", paddock.name, x, y))
            proposed[animal] = self.xy[animal]
            self.heading[animal] += np.pi

    def record_fixes(self, hour: float) -> None:
        error = STORM_GNSS_ERROR_M if is_between(hour, layout.STORM_HOURS) else GNSS_ERROR_M
        noisy = self.xy + self.rng.normal(0, error, self.xy.shape)
        for animal in range(layout.N_ANIMALS):
            if not is_silent(animal, hour):
                self.fixes.append((animal, hour, noisy[animal, 0], noisy[animal, 1]))


def herd_target(hour: float, paddock: Paddock) -> np.ndarray:
    """Where the herd drifts: around the paddock centre, or towards B during the move."""
    cx, cy = paddock.centre
    if is_moving(hour):
        return np.array([cx, cy])
    x0, y0, x1, y1 = paddock.border
    wander_x = paddock.roam * (x1 - x0) * np.sin(2 * np.pi * hour / 7.3)
    wander_y = paddock.roam * (y1 - y0) * np.sin(2 * np.pi * hour / 11.1 + 1.0)
    return np.array([cx + wander_x, cy + wander_y])


def escape_target(xy: np.ndarray, paddock: Paddock) -> tuple[float, float]:
    """A point ``ESCAPE_DEPTH_M`` beyond the border side nearest to the animal."""
    x0, y0, x1, y1 = paddock.border
    x, y = xy
    sides = {
        x - x0: (x0 - ESCAPE_DEPTH_M, y),
        x1 - x: (x1 + ESCAPE_DEPTH_M, y),
        y - y0: (x, y0 - ESCAPE_DEPTH_M),
        y1 - y: (x, y1 + ESCAPE_DEPTH_M),
    }
    return sides[min(sides)]


def step_length(hour: float) -> float:
    if is_moving(hour):
        return MOVING_STEP_M
    local = (layout.START + pd.Timedelta(hours=hour)).tz_convert(layout.TIME_ZONE)
    local = local.hour + local.minute / 60
    return GRAZING_STEP_M if is_between(local, DAY_HOURS_LOCAL) else RESTING_STEP_M


def find_escaping(hour: float) -> set[int]:
    return {
        animal
        for animal, start, minutes in layout.ESCAPES
        if is_between(hour, (start, start + minutes / 60))
    }


def is_moving(hour: float) -> bool:
    return is_between(hour, (layout.MOVE_HOUR, layout.MOVE_HOUR + layout.MOVE_HOURS))


def is_silent(animal: int, hour: float) -> bool:
    silent_animal, start, end = layout.ONE_SILENT
    return is_between(hour, layout.HERD_SILENT_HOURS) or (
        animal == silent_animal and is_between(hour, (start, end))
    )


def is_between(value: float, bounds: tuple[float, float]) -> bool:
    return bounds[0] <= value < bounds[1]


def simulate_herd() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Fixes and cue events of the demo herd, as bundle tables."""
    walk = HerdWalk(np.random.default_rng(layout.SEED))
    walk.run()
    fixes = to_table(walk.fixes, ["animal", "hour", "x", "y"])
    events = to_table(walk.events, ["animal", "hour", "kind", "fence_name", "x", "y"])
    return fixes.drop(columns=["x", "y"]), events.drop(columns=["x", "y"]).assign(n_cues=1)


def to_table(rows: list[tuple], columns: list[str]) -> pd.DataFrame:
    """Animal names, UTC times and degrees from simulation rows."""
    frame = pd.DataFrame(rows, columns=columns)
    frame["animal"] = [animal_name(animal) for animal in frame["animal"]]
    frame["time"] = (layout.START + pd.to_timedelta(frame.pop("hour"), unit="h")).dt.round("s")
    frame["lat"], frame["lon"] = layout.to_degrees(frame["x"].to_numpy(), frame["y"].to_numpy())
    return frame.assign(source="demo")


def animal_name(animal: int) -> str:
    return f"D{animal + 1:02d}"
