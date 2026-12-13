# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — demo.series                                         ║
# ║  « a hot spell and one storm »                                   ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Hourly weather with a daily cycle, three hot                    ║
# ║  days and rain; Hp30, ap30 and Kp with one                       ║
# ║  geomagnetic storm. All made up.                                 ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Made-up hourly weather with a hot spell, and space weather with one storm."""

from __future__ import annotations

import numpy as np
import pandas as pd

from fencelens.demo import layout
from fencelens.model.series import SeriesBundle, SeriesSource

WEATHER_SOURCE = SeriesSource(
    "demo", "Demo weather (made up)", 60, "CC0", "Synthetic data made by fencelens"
)
SPACE_WEATHER_SOURCE = SeriesSource(
    "demo", "Demo indices (made up)", 30, "CC0", "Synthetic data made by fencelens"
)
# One day either side, so the daily table has weather for the first and last day.
MARGIN = pd.Timedelta(days=1)
STORM_HP30 = 6.67
WARMEST_HOUR = 15
HOT_EXTRA_C = 9.0
PEAK_RADIATION = 820.0
SUNNY_RADIATION = 300.0  # W/m²; above it the whole hour counts as sunshine
CLOUD_FACTOR = 0.3
RAIN_DAYS = (3, 10)
RAIN_HOURS = (14, 18)
RAIN_MM = 1.5


def build_weather() -> SeriesBundle:
    """Hourly weather: a daily cycle, three hot days and two rainy afternoons."""
    times = series_times("1h")
    rng = np.random.default_rng(layout.SEED + 1)
    local_hour = times.tz_convert(layout.TIME_ZONE).hour.to_numpy()
    day = ((times - layout.START) // pd.Timedelta(days=1)).to_numpy()
    daily = np.sin(2 * np.pi * (local_hour - WARMEST_HOUR + 6) / 24)
    is_hot = (day >= layout.HOT_DAYS[0]) & (day < layout.HOT_DAYS[1])
    is_rain = np.isin(day, RAIN_DAYS) & (local_hour >= RAIN_HOURS[0]) & (local_hour < RAIN_HOURS[1])
    radiation = np.clip(PEAK_RADIATION * np.sin(np.pi * (local_hour - 5) / 16), 0, None)
    radiation = np.where(is_rain, CLOUD_FACTOR * radiation, radiation)
    noise = rng.normal(0, 1, (3, len(times)))
    table = pd.DataFrame(
        {
            "time": times,
            "air_temp": 16 + 6 * daily + np.where(is_hot, HOT_EXTRA_C, 0.0) + 0.6 * noise[0],
            "rel_humidity": np.clip(72 - 18 * daily + 3 * noise[1], 20, 100),
            "wind_speed": np.clip(3 + noise[2], 0, None),
            "shortwave_radiation": radiation,
            "precipitation": np.where(is_rain, RAIN_MM, 0.0),
            "pressure": 1013 + rng.normal(0, 1.5, len(times)),
            "sunshine": np.where(radiation > SUNNY_RADIATION, 60.0, 0.0),
        }
    )
    return SeriesBundle(WEATHER_SOURCE, table)


def build_space_weather() -> SeriesBundle:
    """Half-hourly Hp30 and ap30 with a storm in ``STORM_HOURS``; Kp held for three hours."""
    times = series_times("30min")
    rng = np.random.default_rng(layout.SEED + 2)
    hours = (times - layout.START) / pd.Timedelta(hours=1)
    hp30 = (
        np.round(
            np.clip(1.3 + 0.8 * np.sin(hours / 9) + rng.normal(0, 0.4, len(times)), 0, None) * 3
        )
        / 3
    )
    storm = (hours >= layout.STORM_HOURS[0]) & (hours < layout.STORM_HOURS[1])
    hp30 = np.where(storm, STORM_HP30, hp30)
    table = pd.DataFrame({"time": times, "hp30": hp30, "ap30": np.round(2 ** (hp30 + 1.5))})
    kp = table.groupby(times.floor("3h"))["hp30"].transform("max")
    table["kp"] = np.minimum(np.round(kp * 3) / 3, 9.0)
    return SeriesBundle(SPACE_WEATHER_SOURCE, table)


def series_times(freq: str) -> pd.DatetimeIndex:
    end = layout.START + pd.Timedelta(days=layout.DAYS)
    return pd.date_range(layout.START - MARGIN, end + MARGIN, freq=freq, tz="UTC").as_unit("ms")
