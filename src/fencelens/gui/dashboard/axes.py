# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — gui.dashboard.axes                                  ║
# ║  « local time, in your language »                                ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Date axis in the site's zone with month and                     ║
# ║  weekday names of the interface language;                        ║
# ║  value axes with its decimal separator.                          ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Timeline axes in the site's time zone and the interface's language."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd
import pyqtgraph as pg

from fencelens.i18n import TextCatalog
from fencelens.playback.view import SiteView

N_MONTHS = 12
N_WEEKDAYS = 7
# pyqtgraph's tick format for days ("Mon 05"); the language may write it differently.
DAY_TICK = "%a %d"


@dataclass(frozen=True)
class AxisWords:
    """Month and weekday abbreviations, day format and decimal separator of one language."""

    months: tuple[str, ...]
    weekdays: tuple[str, ...]
    day_format: str
    decimal_separator: str

    @classmethod
    def from_texts(cls, texts: TextCatalog) -> AxisWords:
        """Raises ValueError if a list does not have 12 months or 7 weekdays."""
        return cls(
            read_names(texts, "dashboard.axis.months", N_MONTHS),
            read_names(texts, "dashboard.axis.weekdays", N_WEEKDAYS),
            texts.text("dashboard.axis.day_format"),
            texts.text("report.decimal_separator"),
        )


def read_names(texts: TextCatalog, key: str, count: int) -> tuple[str, ...]:
    names = tuple(name.strip() for name in texts.text(key).split(","))
    if len(names) != count or not all(names):
        raise ValueError(
            f"text {key!r} ({texts.language}) needs {count} comma-separated names, has {len(names)}"
        )
    return names


class SiteTimeAxis(pg.DateAxisItem):
    """Date axis in the site's time zone, summer time included.

    Ticks fall on the zone's offset at the first step; labels are converted
    exactly, so after a clock change a midnight tick reads 01:00 or 23:00.
    """

    def __init__(self, view: SiteView, words: AxisWords) -> None:
        self.zone = view.site.time_zone
        self.words = words
        offset = view.steps[0].tz_convert(self.zone).utcoffset()
        # pyqtgraph counts the offset like time.timezone: seconds west of UTC.
        super().__init__(utcOffset=-offset.total_seconds())

    def set_words(self, words: AxisWords) -> None:
        self.words = words
        self.picture = None
        self.update()

    def tickStrings(self, values: list[float], scale: float, spacing: float) -> list[str]:  # noqa: N802
        spec = next((s for s in self.zoomLevel.tickSpecs if s.spacing == spacing), None)
        if spec is None:
            return super().tickStrings(values, scale, spacing)
        times = pd.to_datetime(values, unit="s", utc=True).tz_convert(self.zone)
        return [format_tick(time, spec.format, self.words) for time in times]


class NumberAxis(pg.AxisItem):
    """A value axis that writes decimals with the language's separator."""

    def __init__(self, words: AxisWords) -> None:
        super().__init__("left")
        self.words = words

    def set_words(self, words: AxisWords) -> None:
        self.words = words
        self.picture = None
        self.update()

    def tickStrings(self, values: list[float], scale: float, spacing: float) -> list[str]:  # noqa: N802
        strings = super().tickStrings(values, scale, spacing)
        return [text.replace(".", self.words.decimal_separator) for text in strings]


def format_tick(time: pd.Timestamp, pattern: str, words: AxisWords) -> str:
    """One tick label in pyqtgraph's tick format, month and weekday names in the language."""
    if pattern == DAY_TICK:
        pattern = words.day_format
    pattern = pattern.replace("%b", words.months[time.month - 1].replace("%", "%%"))
    pattern = pattern.replace("%a", words.weekdays[time.day_of_week].replace("%", "%%"))
    text = time.strftime(pattern)
    if "%f" in pattern:
        return text[:-3].replace(".", words.decimal_separator)
    return text.lstrip("0") if "%Y" in pattern else text
