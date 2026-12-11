# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — weather.units                                       ║
# ║  « file units to shared units »                                  ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Factor and offset per variable and unit.                        ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Units weather files and providers may meet, and how each becomes the shared unit.

Each entry is (factor, offset): shared value = file value × factor + offset.
"""

from __future__ import annotations

import pandas as pd

KELVIN_OFFSET = -273.15
FAHRENHEIT_FACTOR = 5 / 9
FAHRENHEIT_OFFSET = -32 * 5 / 9
UNIT_CONVERSIONS: dict[str, dict[str, tuple[float, float]]] = {
    "air_temp": {
        "°C": (1.0, 0.0),
        "K": (1.0, KELVIN_OFFSET),
        "°F": (FAHRENHEIT_FACTOR, FAHRENHEIT_OFFSET),
    },
    "rel_humidity": {"%": (1.0, 0.0), "fraction": (100.0, 0.0)},
    "wind_speed": {"m/s": (1.0, 0.0), "km/h": (1 / 3.6, 0.0)},
    "shortwave_radiation": {"W/m²": (1.0, 0.0)},
    "precipitation": {"mm": (1.0, 0.0)},
    "pressure": {"hPa": (1.0, 0.0), "mbar": (1.0, 0.0), "kPa": (10.0, 0.0), "Pa": (0.01, 0.0)},
    "sunshine": {"min": (1.0, 0.0), "h": (60.0, 0.0), "s": (1 / 60, 0.0)},
}


def convert(values: pd.Series, variable: str, unit: str) -> pd.Series:
    """``values`` in ``unit`` as the shared unit of ``variable``."""
    factor, offset = UNIT_CONVERSIONS[variable][unit]
    return values * factor + offset
