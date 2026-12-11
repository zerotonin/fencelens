# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — spaceweather.gfz                                    ║
# ║  « only the period is sent »                                     ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Hp30, ap30 and Kp from the GFZ Potsdam                          ║
# ║  web service.                                                    ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Geomagnetic indices Hp30, ap30 and Kp from the GFZ Potsdam web service.

Only the study period (start and end time) is sent. The fetch code is
copied from DaVaSus (Decisions D13); the format is in
:mod:`fencelens.spaceweather.gfz_format`.
"""

from __future__ import annotations

import json

from fencelens.errors import FetchError
from fencelens.model.series import Period, SeriesBundle, SeriesSource, pad_to_days
from fencelens.net import FetchPlan, fetch_text
from fencelens.spaceweather.gfz_format import (
    ATTRIBUTION,
    INDICES,
    INTERVAL_MINUTES,
    LICENCE,
    build_table,
    parse_index,
)

API_URL = "https://kp.gfz.de/app/json/?start={start}&end={end}&index={index}"


class GfzProvider:
    """Hp30, ap30 and Kp for a period."""

    name = "gfz"

    def plan(self, period: Period) -> FetchPlan:
        """One request per index; they reveal only the period."""
        start, end = (time.strftime("%Y-%m-%dT%H:%M:%SZ") for time in pad_to_days(period))
        urls = tuple(API_URL.format(start=start, end=end, index=index) for index in INDICES)
        sent = (f"kp.gfz.de: the period {start[:10]} to {end[:10]} (3 requests)",)
        return FetchPlan(sent, urls)

    def fetch(self, plan: FetchPlan) -> SeriesBundle:
        """Download the planned indices into one 30-minute table.

        Raises:
            FetchError: If an answer does not hold its index.
        """
        indices = {}
        for index, url in zip(INDICES, plan.urls, strict=True):
            try:
                indices[index] = parse_index(json.loads(fetch_text(url)), index)
            except KeyError:
                raise FetchError(f"kp.gfz.de sent no {index} values") from None
            except (ValueError, TypeError) as error:
                raise FetchError(
                    f"kp.gfz.de: the {index} answer cannot be read ({error})"
                ) from None
        start, end = indices["Hp30"]["time"].min(), indices["Hp30"]["time"].max()
        source = SeriesSource(
            provider=self.name,
            label=f"GFZ {start:%Y-%m-%d} to {end:%Y-%m-%d}",
            interval_minutes=INTERVAL_MINUTES,
            licence=LICENCE,
            attribution=ATTRIBUTION,
            request="\n".join(plan.sent),
        )
        return SeriesBundle(source, build_table(indices))
