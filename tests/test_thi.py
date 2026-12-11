# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_thi                                            ║
# ║  « published numbers »                                           ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Both THI formulas and gap propagation.                          ║
# ╚══════════════════════════════════════════════════════════════════╝
"""THI formulas give the published values and propagate gaps."""

from __future__ import annotations

import math

import pandas as pd
import pytest

from fencelens.weather.thi import compute_thi_adjusted, compute_thi_nrc


def test_nrc_thi_of_a_hot_humid_day():
    # 30 °C, 60 %: 86 - (0.55 - 0.33) * (54 - 26.8) = 80.016
    assert compute_thi_nrc(pd.Series([30.0]), pd.Series([60.0]))[0] == pytest.approx(80.016)


def test_adjusted_thi_adds_sun_and_subtracts_wind():
    weather = pd.DataFrame(
        {
            "air_temp": [30.0],
            "rel_humidity": [60.0],
            "wind_speed": [2.0],
            "shortwave_radiation": [800.0],
        }
    )
    expected = 4.51 + 80.016 - 1.992 * 2.0 + 0.0068 * 800.0
    assert compute_thi_adjusted(weather)[0] == pytest.approx(expected)


def test_a_missing_component_gives_no_thi():
    weather = pd.DataFrame(
        {
            "air_temp": [30.0],
            "rel_humidity": [60.0],
            "wind_speed": [math.nan],
            "shortwave_radiation": [0.0],
        }
    )
    assert math.isnan(compute_thi_adjusted(weather)[0])
