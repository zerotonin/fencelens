# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — playback_data                                       ║
# ║  « the fence site, ready to play »                               ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  The synthetic fence site derived and loaded                     ║
# ║  for playback, with or without weather.                          ║
# ╚══════════════════════════════════════════════════════════════════╝
"""The synthetic fence site (``fence_data``) derived and loaded for playback."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pandas as pd

from fence_data import START, build_site_inputs
from fencelens.constants import WEATHER_UNITS
from fencelens.measures.pipeline import run_derive
from fencelens.playback.view import SiteView, StoredResults, build_site_view

ANIMALS = pd.DataFrame({"animal_id": [1, 2], "label": ["Ada", "Bea"], "collar_id": [None, "C-2"]})


def build_weather(hours: int = 72) -> pd.DataFrame:
    """Hourly values labelled at the end of each hour: 20 °C, 50 %, 1 mm."""
    times = START + pd.to_timedelta(np.arange(1, hours + 1), unit="h")
    table = pd.DataFrame({"time": times, **dict.fromkeys(WEATHER_UNITS, np.nan)})
    return table.assign(air_temp=20.0, rel_humidity=50.0, precipitation=1.0)


def build_view(with_weather: bool = False, zone: str | None = None) -> SiteView:
    """The synthetic site; ``zone`` replaces its time zone (default Europe/Berlin)."""
    inputs = build_site_inputs((build_weather(),) if with_weather else ())
    if zone is not None:
        inputs = replace(inputs, site=replace(inputs.site, time_zone=zone))
    derived = run_derive(inputs)
    stored = StoredResults(
        periods=derived.periods,
        daily=derived.daily,
        episodes=derived.episodes,
        animals=ANIMALS,
    )
    return build_site_view(inputs, stored)
