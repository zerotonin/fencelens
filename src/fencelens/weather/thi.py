# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — weather.thi                                         ║
# ║  « heat load from weather components »                           ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  NRC (1971) and the wind- and solar-adjusted                     ║
# ║  index of Mader et al. (2006).                                   ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Temperature-humidity index, computed from weather components when needed.

Copied from DaVaSus (Decisions D13) so both projects compute the same THI.

References:
    NRC (1971) A guide to environmental research on animals. National
        Academy of Sciences, Washington DC.
    Mader, T. L., Davis, M. S., Brown-Brandl, T. (2006) Environmental factors
        influencing heat stress in feedlot cattle. J. Anim. Sci. 84, 712-719.
    Gaughan, J. B., Mader, T. L., Holt, S. M., Lisle, A. (2008) A new heat load
        index for feedlot cattle. J. Anim. Sci. 86, 226-234.
"""

from __future__ import annotations

import pandas as pd

ADJUSTED_OFFSET = 4.51
WIND_COOLING = 1.992
SOLAR_LOADING = 0.0068


def compute_thi_nrc(air_temp: pd.Series, rel_humidity: pd.Series) -> pd.Series:
    """NRC (1971) THI from air temperature (°C) and relative humidity (%)."""
    fahrenheit = 1.8 * air_temp + 32.0
    return fahrenheit - (0.55 - 0.0055 * rel_humidity) * (1.8 * air_temp - 26.8)


def compute_thi_adjusted(weather: pd.DataFrame) -> pd.Series:
    """THI adjusted for wind cooling and solar loading (Mader 2006, Gaughan 2008).

    ``weather`` needs ``air_temp``, ``rel_humidity``, ``wind_speed`` (m/s) and
    ``shortwave_radiation`` (incoming, W/m²); NaN in any gives NaN.
    """
    base = compute_thi_nrc(weather["air_temp"], weather["rel_humidity"])
    return (
        ADJUSTED_OFFSET
        + base
        - WIND_COOLING * weather["wind_speed"]
        + SOLAR_LOADING * weather["shortwave_radiation"]
    )
