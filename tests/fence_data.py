# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — fence_data                                          ║
# ║  « two square paddocks and a herd »                              ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Synthetic site with fences, events and fixes                    ║
# ║  at made-up coordinates.                                         ║
# ╚══════════════════════════════════════════════════════════════════╝
"""A synthetic site in local metres, at made-up coordinates.

Three days from ``START``. "North" (0..200 m east, 0..200 m north) is
active first and widened to 250 m east at hour 30. "South" (0..200 m east,
-300..-100 m north, with an exclusion zone) is saved at hour 46 and named
by events from hour 50; animal 2 still reports North at hour 50.5. The
herd moves at hour 51. Animal 1 escapes 30 m north of North at hour 20;
animal 2 sends no position on 2 June (local time).
"""

from __future__ import annotations

import json

import numpy as np
import pandas as pd

from fencelens.fences.geometry import EARTH_RADIUS_M
from fencelens.model.derived import SiteInputs
from fencelens.model.site import SiteInfo

CENTRE = (50.0, 10.0)
ZONE = "Europe/Berlin"
START = pd.Timestamp("2026-06-01T00:00Z")
SCALE = np.pi / 180.0 * EARTH_RADIUS_M
MOVE_HOUR = 51


def at(hours: float) -> pd.Timestamp:
    return START + pd.Timedelta(hours=hours)


def to_degrees(x: float, y: float) -> tuple[float, float]:
    """(lat, lon) of a point ``x`` m east and ``y`` m north of the centre."""
    return CENTRE[0] + y / SCALE, CENTRE[1] + x / (SCALE * np.cos(np.radians(CENTRE[0])))


def ring(x0: float, y0: float, x1: float, y1: float) -> str:
    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
    return json.dumps([[to_degrees(x, y)[1], to_degrees(x, y)[0]] for x, y in corners])


FENCES = pd.DataFrame(
    [
        (1, "North", at(-24)),
        (2, "North", at(30)),
        (3, "South", at(46)),
        (4, "Spare", at(-24)),
    ],
    columns=["fence_id", "name", "version_time"],
)
RINGS = pd.DataFrame(
    [
        (1, "border", 0, ring(0, 0, 200, 200)),
        (2, "border", 0, ring(0, 0, 250, 200)),
        (3, "border", 0, ring(0, -300, 200, -100)),
        (3, "exclusion", 1, ring(50, -250, 100, -200)),
        (4, "border", 0, ring(-500, -500, -400, -400)),
    ],
    columns=["fence_id", "kind", "ring_no", "coordinates"],
)


def build_events() -> pd.DataFrame:
    rows = [(1, at(h), "sound", 1, "North") for h in (2, 10, 20, 40)]
    rows += [(1, at(20.1), "pulse", 1, "North"), (2, at(50.5), "sound", 1, "North")]
    rows += [(2, at(h), "sound", 1, "South") for h in (50, 60, 70)]
    return pd.DataFrame(rows, columns=["animal_id", "time", "kind", "n_cues", "fence_name"])


def build_fixes() -> pd.DataFrame:
    """Every 10 min for 72 h; inside North until the move, then inside South."""
    times = pd.date_range(START, at(72), freq="10min", inclusive="left")
    frames = []
    for animal in (1, 2):
        hours = (times - START).total_seconds() / 3600
        x = np.where(hours < MOVE_HOUR, 100.0, 150.0)
        y = np.where(hours < MOVE_HOUR, 100.0, -150.0)
        if animal == 1:
            y = np.where((hours >= 20) & (hours < 20.5), 230.0, y)
        keep = ~((animal == 2) & (hours >= 22) & (hours < 46))
        lat, lon = to_degrees(x[keep], y[keep])
        frames.append(
            pd.DataFrame({"animal_id": animal, "time": times[keep], "lat": lat, "lon": lon})
        )
    return pd.concat(frames, ignore_index=True)


def build_site_inputs(weather: tuple[pd.DataFrame, ...] = ()) -> SiteInputs:
    return SiteInputs(
        site=SiteInfo("Demo", ZONE, CENTRE),
        fixes=build_fixes(),
        events=build_events(),
        fences=FENCES,
        rings=RINGS,
        weather=weather,
        space_weather=pd.DataFrame(
            {"time": [at(0), at(24)], "hp30": [2.0, 7.0], "ap30": 0.0, "kp": 0.0}
        ),
    )
