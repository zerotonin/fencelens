# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — series_data                                         ║
# ║  « tiny synthetic series »                                       ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Weather and space-weather bundles and GFZ                       ║
# ║  files for model and CLI tests.                                  ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Small synthetic weather and space-weather series and GFZ files for tests."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from fencelens.model.series import (
    SPACE_WEATHER_COLUMNS,
    WEATHER_COLUMNS,
    SeriesBundle,
    SeriesSource,
)

START = pd.Timestamp("2026-06-01T08:00Z")
HALF_HOURS = [f"2024-07-25T{h:02d}:{m:02d}:00Z" for h in range(7) for m in (0, 30)]
GFZ_PAYLOADS = {
    "Hp30": {"datetime": HALF_HOURS, "Hp30": [2.0, -1, *[0.667] * 12], "meta": {}},
    "ap30": {"datetime": HALF_HOURS, "ap30": [7.0, 3.0, *[3.0] * 12], "meta": {}},
    "Kp": {"datetime": ["2024-07-25T00:00:00Z", "2024-07-25T03:00:00Z"], "Kp": [1.333, 2.0]},
}


def weather_bundle(label: str = "Test station", minutes: int = 10, rows: int = 6) -> SeriesBundle:
    times = pd.date_range(START, periods=rows, freq=f"{minutes}min", tz="UTC").as_unit("ms")
    table = pd.DataFrame({"time": times})
    for column in WEATHER_COLUMNS[1:]:
        table[column] = 1.0
    table["air_temp"] = [15.0 + i for i in range(rows)]
    table["pressure"] = 1010.0
    source = SeriesSource(
        "test",
        label,
        minutes,
        "CC BY 4.0",
        "Test service",
        station_id="00001",
        position=(50.0, 10.0),
        distance_km=2.0,
    )
    return SeriesBundle(source, table)


def space_weather_bundle(label: str = "Test indices", start: pd.Timestamp = START) -> SeriesBundle:
    times = pd.date_range(start, periods=4, freq="30min", tz="UTC").as_unit("ms")
    table = pd.DataFrame({"time": times})
    for column in SPACE_WEATHER_COLUMNS[1:]:
        table[column] = 1.0
    return SeriesBundle(SeriesSource("test", label, 30, "CC BY 4.0", "Test indices"), table)


def write_gfz_files(folder: Path, payloads: dict = GFZ_PAYLOADS) -> list[Path]:
    """GFZ JSON files as the web service returns them, one per index."""
    paths = []
    for index, payload in payloads.items():
        path = folder / f"gfz_{index}.json"
        path.write_text(json.dumps(payload), encoding="utf-8")
        paths.append(path)
    return paths
