# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — model.times                                         ║
# ║  « numbers, not objects »                                        ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Time-zone-aware times as UTC datetime64                         ║
# ║  for fast searches and comparisons.                              ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Stored times as plain numbers for vectorised comparisons."""

from __future__ import annotations

import numpy as np
import pandas as pd


def to_utc_ns(times: pd.Series | pd.DatetimeIndex) -> np.ndarray:
    """Times as UTC ``datetime64[ns]``, without a Python object per value.

    ``Series.to_numpy()`` on time-zone-aware times builds one ``Timestamp``
    per row, which costs seconds for a site's million positions. Naive times
    are taken as UTC (as stored); an empty column of any type gives an empty array.
    """
    utc = pd.DatetimeIndex(pd.to_datetime(times, utc=True))
    return utc.tz_localize(None).as_unit("ns").to_numpy()
