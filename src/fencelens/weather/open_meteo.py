# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — weather.open_meteo                                  ║
# ║  « ERA5 for a rounded position »                                 ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Hourly reanalysis weather; only the centre                      ║
# ║  rounded to 0.1 degree is sent.                                  ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Hourly reanalysis weather from the Open-Meteo historical API (ERA5).

Quirks handled here and nowhere else:

- The site centre is rounded to ``SENT_COORDINATE_STEP_DEG`` (0.1°, about
  10 km) before it is sent; nothing else about the site is sent.
- Times are requested in GMT and labelled at the end of the hour for sums
  and means (precipitation, radiation, sunshine), as the API delivers them.
- Wind is requested in m/s; sunshine duration arrives in seconds.
- The grid cell used is returned by the service and stored as the position.
- Free for non-commercial use; data under CC BY 4.0.
"""

from __future__ import annotations

import json
from urllib.parse import urlencode

import numpy as np
import pandas as pd

from fencelens.constants import CC_BY_4, SECONDS_PER_MINUTE
from fencelens.errors import FetchError
from fencelens.geo import compute_distance_km
from fencelens.model.series import (
    WEATHER_COLUMNS,
    SeriesBundle,
    SeriesSource,
    drop_repeated_times,
)
from fencelens.net import FetchPlan, fetch_text
from fencelens.weather.base import WeatherRequest, round_coordinates

API_URL = "https://archive-api.open-meteo.com/v1/archive"
LICENCE = CC_BY_4
ATTRIBUTION = "Weather data by Open-Meteo.com (ERA5, Copernicus Climate Change Service)"
INTERVAL_MINUTES = 60
# ERA5 reaches the archive about five days late; later dates are refused.
ARCHIVE_LAG_DAYS = 5
VARIABLES = {
    "temperature_2m": ("air_temp", 1.0),
    "relative_humidity_2m": ("rel_humidity", 1.0),
    "wind_speed_10m": ("wind_speed", 1.0),
    "shortwave_radiation": ("shortwave_radiation", 1.0),
    "precipitation": ("precipitation", 1.0),
    "surface_pressure": ("pressure", 1.0),
    "sunshine_duration": ("sunshine", 1 / SECONDS_PER_MINUTE),
}


class OpenMeteoProvider:
    """ERA5 hourly weather for the rounded site centre."""

    name = "open_meteo"

    def plan(self, request: WeatherRequest) -> FetchPlan:
        """One request; the only site detail in it is the rounded centre."""
        lat, lon = round_coordinates(request.require_centre())
        start, end = request.padded_days()
        end = min(end, pd.Timestamp.now(tz="UTC").floor("D") - pd.Timedelta(days=ARCHIVE_LAG_DAYS))
        if end < start:
            raise FetchError("Open-Meteo has no reanalysis yet for this period (about 5 days late)")
        query = {
            "latitude": f"{lat:.1f}",
            "longitude": f"{lon:.1f}",
            "start_date": start.strftime("%Y-%m-%d"),
            "end_date": end.strftime("%Y-%m-%d"),
            "hourly": ",".join(VARIABLES),
            "wind_speed_unit": "ms",
            "timezone": "GMT",
        }
        url = f"{API_URL}?{urlencode(query)}"
        sent = (f"archive-api.open-meteo.com: position {lat:.1f}, {lon:.1f} (rounded) and dates",)
        return FetchPlan(sent, (url,))

    def fetch(self, request: WeatherRequest, plan: FetchPlan) -> SeriesBundle:
        """Download the planned request into one hourly table."""
        payload = load_payload(fetch_text(plan.urls[0]))
        table = parse_payload(payload)
        table, repeats = drop_repeated_times(request.clip(table))
        if repeats.count:
            raise FetchError(f"Open-Meteo sent {repeats.count} times twice with different values")
        cell = (float(payload["latitude"]), float(payload["longitude"]))  # checked on load
        centre = request.require_centre()
        distance = compute_distance_km(np.array([cell[0]]), np.array([cell[1]]), centre)[0]
        source = SeriesSource(
            provider=self.name,
            label=f"Open-Meteo ERA5 {cell[0]:.2f}, {cell[1]:.2f}",
            interval_minutes=INTERVAL_MINUTES,
            licence=LICENCE,
            attribution=ATTRIBUTION,
            request="\n".join(plan.sent),
            position=cell,
            distance_km=float(distance),
        )
        return SeriesBundle(source, table)


def load_payload(text: str) -> dict:
    """The JSON answer, checked for the keys every answer must have.

    Raises:
        FetchError: If it is not JSON or lacks the grid cell.
    """
    try:
        payload = json.loads(text)
    except ValueError:
        raise FetchError("Open-Meteo sent an answer that is not JSON (service down?)") from None
    if not isinstance(payload, dict):
        raise FetchError("Open-Meteo sent an answer fencelens cannot read")
    if payload.get("error") or "latitude" not in payload or "longitude" not in payload:
        raise FetchError(f"Open-Meteo sent no weather ({payload.get('reason', 'no reason given')})")
    return payload


def parse_payload(payload: dict) -> pd.DataFrame:
    """The ``hourly`` block as time + shared variables.

    Raises:
        FetchError: If the answer has no hourly values.
    """
    hourly = payload.get("hourly")
    if not hourly or "time" not in hourly:
        raise FetchError(f"Open-Meteo sent no hourly values ({payload.get('reason', 'no reason')})")
    try:
        times = pd.to_datetime(pd.Series(hourly["time"]), format="ISO8601").dt.tz_localize("UTC")
    except (ValueError, TypeError):
        raise FetchError("Open-Meteo sent times fencelens cannot read") from None
    table = pd.DataFrame({"time": times.dt.as_unit("ms")})
    for name, (variable, factor) in VARIABLES.items():
        values = hourly.get(name) or [None] * len(table)
        if len(values) != len(table):
            raise FetchError(
                f"Open-Meteo sent {len(values)} values of {name} for {len(table)} times"
            )
        table[variable] = pd.to_numeric(pd.Series(values), errors="coerce") * factor
    return table[list(WEATHER_COLUMNS)].astype(dict.fromkeys(WEATHER_COLUMNS[1:], float))
