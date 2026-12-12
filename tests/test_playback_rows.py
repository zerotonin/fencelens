# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_playback_rows                                  ║
# ║  « units, clocks and languages »                                 ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Panel rows and the herd table in English                        ║
# ║  and German.                                                     ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Panel rows and the herd table in the user's language."""

from __future__ import annotations

import pandas as pd
import pytest

from fence_data import at
from fencelens.fences.geometry import Place
from fencelens.i18n import TextCatalog
from fencelens.playback.rows import (
    DASH,
    Panels,
    ValueText,
    build_herd_table,
    describe_animal,
    describe_fence,
    describe_space_weather,
    describe_time,
    describe_weather,
)
from playback_data import build_view


@pytest.fixture(scope="module")
def view():
    return build_view(with_weather=True)


def rows_of(rows):
    return dict(rows)


def test_value_text_uses_the_language():
    german = ValueText(TextCatalog.load("de"), "Europe/Berlin")
    assert german.number(1.25, 1, "m") == "1,2 m"
    assert german.number(float("nan"), 1) == DASH
    assert german.local(pd.Timestamp("2026-06-01T10:00Z")) == "01.06.2026 12:00 CEST"
    assert german.utc(pd.Timestamp("2026-06-01T10:00Z")) == "01.06.2026 10:00 UTC"


def test_time_rows_say_local_and_utc(view):
    rows = rows_of(describe_time(Panels.build(view, TextCatalog.load("en")), view.step_of(at(10))))
    assert rows["Local time"].endswith("CEST") and rows["UTC"].endswith("UTC")
    assert rows["Positions this step"] == "2 of 2" and rows["Study day"] == "1 of 4"
    assert rows["Shown on the map"] == "2 of 2"


def test_fence_rows_name_the_fence_or_the_candidates(view):
    panels = Panels.build(view, TextCatalog.load("en"))
    clear = rows_of(describe_fence(panels, view.step_of(at(10))))
    assert clear["Fence status"] == "clear" and clear["Fence"] == "North"
    switching = rows_of(describe_fence(panels, view.step_of(at(50.2))))
    assert switching["Fence status"] == "switching" and "South" in switching["Fence"]


def test_weather_and_space_weather_rows(view):
    panels = Panels.build(view, TextCatalog.load("en"))
    weather = rows_of(describe_weather(panels, view.step_of(at(3))))
    assert weather["Air temperature"] == "20.0 °C" and weather["Precipitation"] == "1.0 mm"
    space = rows_of(describe_space_weather(panels, view.step_of(at(24.1))))
    assert space["Hp30"] == "7.00" and space["GNSS precision"].startswith("reduced")


def test_panels_without_data_say_so():
    view = build_view()
    panels = Panels.build(view, TextCatalog.load("en"))
    assert not view.has_weather
    assert rows_of(describe_weather(panels, 0)) == {"Status": "no weather for this site"}


def test_animal_rows_and_herd_table(view):
    panels = Panels.build(view, TextCatalog.load("en"))
    k = view.step_of(at(20.2))
    rows = rows_of(describe_animal(panels, k, 0))
    assert rows["Place"] == "outside" and rows["Position age"] == "0 min"
    assert rows["Sound cues / pulses today"] == "3 / 1"
    table = build_herd_table(panels, k)
    assert table[0][:3] == ["Ada", Place.OUTSIDE, 0.0]


def test_missing_times_are_a_dash():
    values = ValueText(TextCatalog.load("en"), "Europe/Berlin")
    assert values.local(pd.NaT) == values.utc(pd.NaT) == "–"
