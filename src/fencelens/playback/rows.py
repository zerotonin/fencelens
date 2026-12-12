# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — playback.rows                                       ║
# ║  « every value says its unit and its clock »                     ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Panel rows and the herd table in the user's                     ║
# ║  language; local time or UTC, never unsaid.                      ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Label and value texts of the dashboard panels, in the user's language.

Every row says whether a time is local or UTC; numbers use the language's
decimal separator; a missing value is a dash.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

from fencelens.constants import HP30_STORM_THRESHOLD
from fencelens.i18n import TextCatalog
from fencelens.model.vocabulary import FenceStatus
from fencelens.playback.series import (
    PLACE_NAMES,
    compute_cues_so_far,
    compute_cues_today,
    compute_herd_snapshot,
    compute_positions,
)
from fencelens.playback.view import SiteView

Rows = list[tuple[str, str]]
DASH = "–"
PLACE_KEYS = {code: name.lower() for name, code in PLACE_NAMES.items()}
WEATHER_ROWS = (
    ("air_temp", 1, "°C"),
    ("rel_humidity", 0, "%"),
    ("thi", 1, ""),
    ("thi_adjusted", 1, ""),
    ("precipitation", 1, "mm"),
    ("wind_speed", 1, "m/s"),
    ("shortwave_radiation", 0, "W/m²"),
    ("pressure", 0, "hPa"),
)
SPACE_WEATHER_ROWS = (("hp30", 2, ""), ("ap30", 0, "nT"), ("kp", 2, ""))


class ValueText:
    """Numbers and times as text in one language and time zone."""

    def __init__(self, texts: TextCatalog, time_zone: str) -> None:
        self.texts = texts
        self.zone = time_zone

    def number(self, value: float | None, digits: int, unit: str = "") -> str:
        if value is None or not math.isfinite(float(value)):
            return DASH
        text = f"{float(value):.{digits}f}".replace(
            ".", self.texts.text("report.decimal_separator")
        )
        return f"{text} {unit}".rstrip()

    def local(self, stamp: pd.Timestamp) -> str:
        """Local time with the zone's abbreviation (CET, CEST, ...)."""
        if pd.isna(stamp):
            return DASH
        local = stamp.tz_convert(self.zone)
        return f"{local.strftime(self.texts.text('report.time_format'))} {local.tzname()}"

    def utc(self, stamp: pd.Timestamp) -> str:
        if pd.isna(stamp):
            return DASH
        return f"{stamp.strftime(self.texts.text('report.time_format'))} UTC"

    def row(self, key: str, value: str) -> tuple[str, str]:
        return self.texts.text(f"dashboard.row.{key}"), value


@dataclass(frozen=True)
class Panels:
    """A site view and how its values are written."""

    view: SiteView
    values: ValueText

    @classmethod
    def build(cls, view: SiteView, texts: TextCatalog) -> Panels:
        return cls(view, ValueText(texts, view.site.time_zone))


def describe_time(panels: Panels, k: int) -> Rows:
    view, values = panels.view, panels.values
    herd = compute_herd_snapshot(view, k)
    day_starts = np.unique(view.day_start_of_step)
    day = int(np.searchsorted(day_starts, view.day_start_of_step[k])) + 1
    return [
        values.row("local_time", values.local(view.steps[k])),
        values.row("utc_time", values.utc(view.steps[k])),
        values.row("study_day", values.texts.text("dashboard.of", n=day, total=len(day_starts))),
        values.row(
            "positions", values.texts.text("dashboard.of", n=herd.n_positions, total=view.n_animals)
        ),
        values.row(
            "shown", values.texts.text("dashboard.of", n=herd.n_shown, total=view.n_animals)
        ),
        values.row("mean_distance", values.number(herd.mean_distance_m, 0, "m")),
        values.row("gnss", describe_gnss(panels, k)),
    ]


def describe_fence(panels: Panels, k: int) -> Rows:
    view, values = panels.view, panels.values
    row = view.period_of_step[k]
    if row < 0:
        return [values.row("fence_status", values.texts.text("dashboard.status.before"))]
    period = view.periods.iloc[row]
    status = str(period["status"])
    name = period["fence_name"] if status == FenceStatus.CLEAR else ", ".join(period["candidates"])
    return [
        values.row("fence_status", values.texts.text(f"dashboard.status.{status}")),
        values.row("fence_name", str(name) if name else DASH),
        values.row("period_start", values.local(period["start_time"])),
        values.row("period_end", values.local(period["end_time"])),
        values.row("period_events", str(int(period["n_events"]))),
    ]


def describe_weather(panels: Panels, k: int) -> Rows:
    view, values = panels.view, panels.values
    if not view.has_weather:
        return [values.row("weather_status", values.texts.text("dashboard.no_weather"))]
    hour = view.steps[k].floor("h")
    weather = view.weather.reindex([hour]).iloc[0]
    rows = [values.row("weather_hour", values.local(hour))]
    rows += [
        values.row(name, values.number(weather.get(name, np.nan), digits, unit))
        for name, digits, unit in WEATHER_ROWS
    ]
    return rows


def describe_space_weather(panels: Panels, k: int) -> Rows:
    view, values = panels.view, panels.values
    if not view.has_space_weather:
        return [values.row("weather_status", values.texts.text("dashboard.no_space_weather"))]
    now = view.space_weather.iloc[k]
    rows = [values.row(name, values.number(now[name], d, u)) for name, d, u in SPACE_WEATHER_ROWS]
    return [*rows, values.row("gnss", describe_gnss(panels, k))]


def describe_gnss(panels: Panels, k: int) -> str:
    hp30 = panels.view.space_weather["hp30"].iloc[k]
    texts = panels.values.texts
    if pd.isna(hp30):
        return texts.text("dashboard.gnss.unknown")
    if hp30 >= HP30_STORM_THRESHOLD:
        return texts.text("dashboard.gnss.reduced", threshold=HP30_STORM_THRESHOLD)
    return texts.text("dashboard.gnss.normal")


def describe_place(panels: Panels, code: int) -> str:
    return panels.values.texts.text(f"dashboard.place.{PLACE_KEYS[int(code)]}")


def describe_animal(panels: Panels, k: int, a: int) -> Rows:
    view, values = panels.view, panels.values
    today, so_far = compute_cues_today(view, k), compute_cues_so_far(view, k)
    herd, shown = compute_herd_snapshot(view, k), compute_positions(view, k)
    return [
        values.row("animal", view.labels[a]),
        values.row("collar", view.collars[a] or DASH),
        values.row("place", describe_place(panels, shown.place[a])),
        values.row("fix_age", values.number(shown.age_steps[a] * step_minutes(view), 0, "min")),
        values.row("depth", values.number(shown.depth_m[a], 1, "m")),
        values.row("distance_to_centroid", values.number(herd.distance_to_centroid[a], 0, "m")),
        values.row("cues_today", f"{today.sound[a]:.0f} / {today.pulse[a]:.0f}"),
        values.row("success_today", values.number(today.success_ratio[a], 2)),
        values.row("cues_so_far", f"{so_far.sound[a]:.0f} / {so_far.pulse[a]:.0f}"),
        values.row("success_so_far", values.number(so_far.success_ratio[a], 2)),
        values.row("escapes_today", f"{today.escape[a]:.0f}"),
    ]


HERD_COLUMNS = (
    "animal",
    "place",
    "fix_age",
    "depth",
    "distance_to_centroid",
    "sound",
    "pulse",
    "success",
)


def build_herd_table(panels: Panels, k: int) -> list[list[object]]:
    """One row per animal: label, place code, depth, distance to centroid and today's cues."""
    view = panels.view
    herd, shown = compute_herd_snapshot(view, k), compute_positions(view, k)
    today = compute_cues_today(view, k)
    return [
        [
            view.labels[a],
            int(shown.place[a]),
            rounded(shown.age_steps[a] * step_minutes(view), 0),
            rounded(shown.depth_m[a], 1),
            rounded(herd.distance_to_centroid[a], 0),
            int(today.sound[a]),
            int(today.pulse[a]),
            rounded(today.success_ratio[a], 2),
        ]
        for a in range(view.n_animals)
    ]


def step_minutes(view: SiteView) -> float:
    return view.step / pd.Timedelta(minutes=1)


def rounded(value: float, digits: int) -> float:
    return round(float(value), digits) if np.isfinite(value) else float("nan")
