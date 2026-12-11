# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — weather.dwd_stations                                ║
# ║  « the station is chosen on this computer »                      ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Station lists parsed and the nearest station                    ║
# ║  covering the study period picked locally.                       ║
# ╚══════════════════════════════════════════════════════════════════╝
"""DWD station lists and the choice of a station, made on this computer.

The station list of a product is downloaded whole; which station is
nearest to the site is decided locally, so only a station id is ever
requested (Decisions D4).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np
import pandas as pd

from fencelens.constants import MIN_STATION_COVERAGE
from fencelens.errors import FetchError
from fencelens.geo import compute_distance_km

STATION_LINE = re.compile(
    r"^(?P<id>\d+)\s+(?P<start>\d{8})\s+(?P<end>\d{8})\s+(?P<height>-?\d+)\s+"
    r"(?P<lat>-?[\d.]+)\s+(?P<lon>-?[\d.]+)\s+(?P<name>.+?)\s{2,}(?P<state>.+?)\s{2,}\S+\s*$"
)
STATION_ID_DIGITS = 5


@dataclass(frozen=True)
class Station:
    """A DWD station that reports a product from ``start`` to ``end`` (UTC days)."""

    station_id: str
    name: str
    lat: float
    lon: float
    start: pd.Timestamp
    end: pd.Timestamp


def parse_station_list(text: str) -> list[Station]:
    """Stations of a ``*_Beschreibung_Stationen.txt`` file (header lines are skipped)."""
    stations = []
    for line in text.splitlines():
        match = STATION_LINE.match(line.strip())
        if match is None:
            continue
        stations.append(
            Station(
                station_id=match["id"].zfill(STATION_ID_DIGITS),
                name=match["name"].strip(),
                lat=float(match["lat"]),
                lon=float(match["lon"]),
                start=pd.Timestamp(match["start"], tz="UTC"),
                end=pd.Timestamp(match["end"], tz="UTC") + pd.Timedelta(days=1),
            )
        )
    return stations


def choose_station(
    stations: list[Station], centre: tuple[float, float], period: tuple[pd.Timestamp, pd.Timestamp]
) -> tuple[Station, float]:
    """The nearest station covering enough of ``period``, and its distance in km.

    Enough is ``MIN_STATION_COVERAGE`` of the period. If no station covers
    that much, the one covering the longest part wins, then the nearest.

    Raises:
        FetchError: If no station reports during the period at all.
    """
    start, end = period
    overlap = np.array(
        [(min(s.end, end) - max(s.start, start)).total_seconds() for s in stations], dtype=float
    )
    if not stations or overlap.max(initial=0.0) <= 0:
        raise FetchError("no DWD station reports during the study period")
    distances = compute_distance_km(
        np.array([s.lat for s in stations]), np.array([s.lon for s in stations]), centre
    )
    coverage = overlap / (end - start).total_seconds()
    if (coverage >= MIN_STATION_COVERAGE).any():
        best = int(np.argmin(np.where(coverage >= MIN_STATION_COVERAGE, distances, np.inf)))
    else:
        best = int(np.lexsort((distances, -overlap))[0])
    return stations[best], float(distances[best])


def find_station(stations: list[Station], station_id: str) -> Station | None:
    """The station ``station_id`` (leading zeros optional), or None."""
    wanted = station_id.zfill(STATION_ID_DIGITS)
    return next((station for station in stations if station.station_id == wanted), None)
