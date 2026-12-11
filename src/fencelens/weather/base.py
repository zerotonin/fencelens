# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — weather.base                                        ║
# ║  « plan first, then fetch »                                      ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  What a weather request is and what an online                    ║
# ║  provider must offer.                                            ║
# ╚══════════════════════════════════════════════════════════════════╝
"""What a weather request is and what an online provider must offer.

An online provider works in two steps, so the user sees what will be sent
before anything about the site leaves the computer: :meth:`plan` (may
download public lists, sends nothing about the site) and :meth:`fetch`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import pandas as pd

from fencelens.constants import SENT_COORDINATE_STEP_DEG
from fencelens.errors import FetchError
from fencelens.model.series import SeriesBundle, pad_to_days
from fencelens.model.site import SiteInfo
from fencelens.net import FetchPlan


@dataclass(frozen=True)
class WeatherRequest:
    """Weather wanted for one site over the period of its fixes (UTC)."""

    site: SiteInfo
    start: pd.Timestamp
    end: pd.Timestamp

    def padded_days(self) -> tuple[pd.Timestamp, pd.Timestamp]:
        """The period widened to whole UTC days."""
        return pad_to_days((self.start, self.end))

    def require_centre(self) -> tuple[float, float]:
        """The site centre.

        Raises:
            FetchError: If the site has none (no fences and no fixes).
        """
        if self.site.centre is None:
            raise FetchError(f"site {self.site.name!r} has no centre to look up weather for")
        return self.site.centre

    def clip(self, table: pd.DataFrame) -> pd.DataFrame:
        """Rows of ``table`` within :meth:`padded_days` (both ends included)."""
        start, end = self.padded_days()
        return table[(table["time"] >= start) & (table["time"] <= end)].reset_index(drop=True)


def round_coordinates(centre: tuple[float, float]) -> tuple[float, float]:
    """``centre`` rounded to ``SENT_COORDINATE_STEP_DEG``: the most a provider may send."""
    step = SENT_COORDINATE_STEP_DEG
    return round(round(centre[0] / step) * step, 1), round(round(centre[1] / step) * step, 1)


class OnlineProvider(Protocol):
    """A weather service fetched over the internet."""

    name: str

    def plan(self, request: WeatherRequest) -> FetchPlan:
        """Decide what to fetch; sends nothing about the site."""
        ...

    def fetch(self, request: WeatherRequest, plan: FetchPlan) -> SeriesBundle:
        """Download ``plan`` and convert it to shared names and units."""
        ...
