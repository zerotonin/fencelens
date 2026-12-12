# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — measures.weather                                    ║
# ║  « every variable from the best source »                         ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Sources combined per variable and hour, THI,                    ║
# ║  daily weather and space weather per site.                       ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Daily weather and space weather of a site.

Weather sources are combined per variable and hour: each hour takes every
variable from the first source that has it, the primary source first, then
the nearest. A station without radiation can so be completed by a second
source, and the adjusted THI computed. Weather times label the end of their
interval and space-weather times its start; both are placed on local days
accordingly.

A daily value needs enough hours: temperature and THI values in all but
``WEATHER_MAX_MISSING_HOURS`` hours of the day, rain in every hour. A day
with the afternoon missing would otherwise report a morning maximum.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from fencelens.constants import (
    HP30_STORM_THRESHOLD,
    WEATHER_MAX_MISSING_HOURS,
    WEATHER_SUMMED,
    WEATHER_UNITS,
)
from fencelens.measures.calendar import HOUR, count_hour_starts, find_local_days
from fencelens.model.report import Finding
from fencelens.model.series import Period
from fencelens.weather.thi import compute_thi_adjusted, compute_thi_nrc

# Variables the daily table uses; reported when no source has them.
DAILY_VARIABLES: tuple[str, ...] = (
    "air_temp",
    "rel_humidity",
    "wind_speed",
    "shortwave_radiation",
    "precipitation",
)


def combine_hourly(sources: tuple[pd.DataFrame, ...]) -> pd.DataFrame:
    """Hourly weather indexed by the hour's end (UTC); each value from the first source with one."""
    hourly = [to_hourly(source) for source in sources if not source.empty]
    if not hourly:
        return pd.DataFrame(columns=list(WEATHER_UNITS), index=pd.DatetimeIndex([], tz="UTC"))
    combined = hourly[0]
    for frame in hourly[1:]:
        combined = combined.combine_first(frame)
    return combined


def to_hourly(source: pd.DataFrame) -> pd.DataFrame:
    """Means per hour; summed variables only where every step of the hour has a value."""
    step = source["time"].drop_duplicates().diff().median()
    steps_per_hour = max(1, round(HOUR / step)) if pd.notna(step) and step > pd.Timedelta(0) else 1
    grouped = source.drop(columns="time").groupby(source["time"].dt.ceil("h"))
    hourly = grouped.mean()
    hourly[list(WEATHER_SUMMED)] = grouped[list(WEATHER_SUMMED)].sum(min_count=steps_per_hour)
    return hourly


def summarise_weather_days(
    sources: tuple[pd.DataFrame, ...], space_weather: pd.DataFrame, zone: str
) -> pd.DataFrame:
    """Daily weather and space weather, indexed by local day."""
    return summarise_hours(combine_hourly(sources), zone).join(
        summarise_space_weather(space_weather, zone), how="outer"
    )


def summarise_hours(hourly: pd.DataFrame, zone: str) -> pd.DataFrame:
    """Mean and maximum temperature and THI per local day, where enough hours have values."""
    if hourly.empty:
        hours = pd.DatetimeIndex([], tz="UTC")
    else:
        hours = pd.date_range(hourly.index.min(), hourly.index.max(), freq="h")
    full = hourly.reindex(hours)
    frame = pd.DataFrame(
        {
            "air_temp": full["air_temp"],
            "thi": compute_thi_nrc(full["air_temp"], full["rel_humidity"]),
            "thi_adjusted": compute_thi_adjusted(full),
            "precipitation": full["precipitation"],
        }
    )
    # An hour belongs to the day its start falls on.
    day = find_local_days(pd.Series(hours - HOUR, index=hours), zone)
    grouped = frame.groupby(day)
    counts = grouped.count()
    expected = count_hour_starts(pd.Series(counts.index, index=counts.index), zone)
    is_enough = counts.ge(expected - WEATHER_MAX_MISSING_HOURS, axis=0)
    return (
        pd.DataFrame(
            {
                "air_temp_mean": grouped["air_temp"].mean(),
                "air_temp_max": grouped["air_temp"].max(),
                "thi_mean": grouped["thi"].mean(),
                "thi_max": grouped["thi"].max(),
                "thi_adjusted_max": grouped["thi_adjusted"].max(),
            }
        )
        .where(is_enough[["air_temp", "air_temp", "thi", "thi", "thi_adjusted"]].to_numpy())
        .assign(
            precipitation=grouped["precipitation"].sum().where(counts["precipitation"] == expected)
        )
    )


def summarise_space_weather(space_weather: pd.DataFrame, zone: str) -> pd.DataFrame:
    """Highest Hp30 per local day and whether it reached a geomagnetic storm."""
    day = find_local_days(space_weather["time"], zone)
    hp30_max = space_weather["hp30"].groupby(day).max()
    is_storm = (hp30_max >= HP30_STORM_THRESHOLD).astype(float).where(hp30_max.notna())
    return pd.DataFrame({"hp30_max": hp30_max, "is_gnss_storm": is_storm})


def find_missing_variables(
    sources: tuple[pd.DataFrame, ...], space_weather: pd.DataFrame, period: Period
) -> Finding:
    """Variables of the daily table that no source has in ``period``."""
    hourly = combine_hourly(sources)
    hourly = hourly[(hourly.index >= period[0]) & (hourly.index <= period[1] + HOUR)]
    has_values = {name: bool(hourly[name].notna().any()) for name in DAILY_VARIABLES}
    in_period = space_weather["time"].between(period[0] - HOUR, period[1])
    has_values["hp30"] = bool(np.any(space_weather.loc[in_period, "hp30"].notna()))
    missing = [name for name, found in has_values.items() if not found]
    return Finding("missing_weather", len(missing), tuple({"variable": name} for name in missing))
