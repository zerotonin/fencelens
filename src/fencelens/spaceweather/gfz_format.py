# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — spaceweather.gfz_format                             ║
# ║  « Hp30, ap30 and Kp on one grid »                               ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  The JSON of the GFZ index service; Kp held                      ║
# ║  for its three hours.                                            ║
# ╚══════════════════════════════════════════════════════════════════╝
"""The JSON format of the GFZ Potsdam index service, online or saved as files.

One JSON object per index: ``datetime`` (UTC) and the values under the
index name; ``-1`` means missing. Kp (3-hourly) is held on the 30-minute
Hp30 grid for its three hours. Copied from DaVaSus (Decisions D13).
"""

from __future__ import annotations

import pandas as pd

from fencelens.constants import CC_BY_4
from fencelens.model.series import SPACE_WEATHER_COLUMNS, drop_repeated_times

INDICES = ("Hp30", "ap30", "Kp")
MISSING = -1.0
# Kp holds for its three hours, the next one starting at the next Kp time.
KP_HOLD = pd.Timedelta(hours=3) - pd.Timedelta(milliseconds=1)
LICENCE = CC_BY_4
ATTRIBUTION = (
    "GFZ Helmholtz Centre for Geosciences: Kp (Matzka et al. 2021), Hp30 and ap30 "
    "(Yamazaki et al. 2022)"
)
INTERVAL_MINUTES = 30


def parse_index(payload: dict, index: str) -> pd.DataFrame:
    """One index as (time, value); ``-1`` becomes NaN.

    Raises:
        KeyError: If the payload does not hold ``index``.
        ValueError: If values and times do not pair up or cannot be read.
    """
    values = pd.to_numeric(pd.Series(payload[index], dtype=float))
    times = pd.to_datetime(pd.Series(payload["datetime"]), utc=True, format="ISO8601")
    if len(values) != len(times):
        raise ValueError(f"{len(values)} {index} values for {len(times)} times")
    if values.empty:
        raise ValueError(f"no {index} values")
    table, repeats = drop_repeated_times(
        pd.DataFrame({"time": times.dt.as_unit("ms"), "value": values})
    )
    if repeats.count:
        raise ValueError(f"{repeats.count} {index} times appear twice with different values")
    values = table["value"]
    return pd.DataFrame({"time": table["time"], index.lower(): values.where(values != MISSING)})


def build_table(indices: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Hp30 and ap30 on their 30-minute grid; Kp held for its three hours."""
    table = indices["Hp30"].merge(indices["ap30"], on="time", how="outer").sort_values("time")
    kp = indices["Kp"].sort_values("time")
    table = pd.merge_asof(table, kp, on="time", tolerance=KP_HOLD, direction="backward")
    columns = list(SPACE_WEATHER_COLUMNS)
    return table[columns].astype(dict.fromkeys(columns[1:], float)).reset_index(drop=True)
