# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_model_times                                    ║
# ║  « numbers, not objects »                                        ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Aware, naive and empty time columns                             ║
# ║  as UTC datetime64.                                              ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Times as plain UTC numbers: aware, naive and empty columns."""

from __future__ import annotations

import numpy as np
import pandas as pd

from fencelens.model.times import to_utc_ns


def test_aware_times_become_utc_numbers():
    times = pd.Series(pd.to_datetime(["2026-06-01 12:00"]).tz_localize("Europe/Berlin"))
    assert to_utc_ns(times)[0] == np.datetime64("2026-06-01T10:00", "ns")


def test_naive_times_are_taken_as_utc_and_empty_columns_give_nothing():
    assert to_utc_ns(pd.Series(pd.to_datetime(["2026-06-01 12:00"])))[0] == np.datetime64(
        "2026-06-01T12:00", "ns"
    )
    empty = to_utc_ns(pd.Series([], dtype=object))
    assert len(empty) == 0 and empty.dtype == np.dtype("datetime64[ns]")
