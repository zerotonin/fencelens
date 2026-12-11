# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_weather_open_meteo                             ║
# ║  « rounded centre only »                                         ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Query, conversion and error handling.                           ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Open-Meteo provider: only the rounded centre is sent; units and errors."""

from __future__ import annotations

import json
from urllib.parse import parse_qs, urlsplit

import pandas as pd
import pytest

from fencelens.errors import FetchError
from fencelens.model.series import WEATHER_COLUMNS
from fencelens.model.site import SiteInfo
from fencelens.weather import open_meteo
from fencelens.weather.base import WeatherRequest, round_coordinates
from fencelens.weather.open_meteo import OpenMeteoProvider

CENTRE = (50.0712, 10.0349)
REQUEST = WeatherRequest(
    SiteInfo("Demo", "Europe/Berlin", CENTRE),
    pd.Timestamp("2026-06-01T08:00Z"),
    pd.Timestamp("2026-06-01T20:00Z"),
)
PAYLOAD = {
    "latitude": 50.1,
    "longitude": 10.0,
    "hourly": {
        "time": ["2026-06-01T00:00", "2026-06-01T01:00", "2026-06-03T00:00"],
        "temperature_2m": [15.0, None, 14.0],
        "relative_humidity_2m": [80, 81, 82],
        "wind_speed_10m": [2.0, 2.5, 3.0],
        "shortwave_radiation": [0, 10, 0],
        "precipitation": [0.0, 0.1, 0.0],
        "surface_pressure": [1001.0, 1001.5, 1002.0],
        "sunshine_duration": [0, 1800, 3600],
    },
}


@pytest.fixture
def sent(monkeypatch):
    urls = []

    def fake_fetch_text(url):
        urls.append(url)
        return json.dumps(PAYLOAD)

    monkeypatch.setattr(open_meteo, "fetch_text", fake_fetch_text)
    return urls


def test_coordinates_are_rounded_to_a_tenth_of_a_degree():
    assert round_coordinates(CENTRE) == (50.1, 10.0)
    assert round_coordinates((-45.87, 170.51)) == (-45.9, 170.5)


def test_only_the_rounded_centre_and_dates_are_sent(sent):
    provider = OpenMeteoProvider()
    provider.fetch(REQUEST, provider.plan(REQUEST))
    (url,) = sent
    query = parse_qs(urlsplit(url).query)
    assert (query["latitude"], query["longitude"]) == (["50.1"], ["10.0"])
    assert (query["start_date"], query["end_date"]) == (["2026-06-01"], ["2026-06-02"])
    assert "50.07" not in url and "10.03" not in url
    assert query["timezone"] == ["GMT"] and query["wind_speed_unit"] == ["ms"]


def test_answer_is_converted_and_clipped_to_the_period(sent):
    provider = OpenMeteoProvider()
    bundle = provider.fetch(REQUEST, provider.plan(REQUEST))
    table = bundle.table
    assert tuple(table.columns) == WEATHER_COLUMNS
    assert len(table) == 2
    assert table["time"].iloc[0] == pd.Timestamp("2026-06-01T00:00Z")
    assert table["sunshine"].tolist() == [0.0, 30.0]
    assert pd.isna(table.loc[1, "air_temp"])
    assert bundle.source.interval_minutes == 60
    assert bundle.source.position == (50.1, 10.0)
    assert bundle.source.distance_km == pytest.approx(4.06, abs=0.05)


def test_an_answer_without_hourly_values_is_named():
    with pytest.raises(FetchError, match="no hourly values .*out of range"):
        open_meteo.parse_payload({"error": True, "reason": "out of range"})


@pytest.mark.parametrize(
    ("answer", "problem"),
    [
        ("<html>502</html>", "not JSON"),
        ("[1]", "cannot read"),
        ('{"error": true, "reason": "Parameter invalid"}', "no weather .Parameter invalid"),
        ('{"hourly": {"time": []}}', "no weather"),
    ],
)
def test_broken_answers_end_in_a_message(monkeypatch, answer, problem):
    monkeypatch.setattr(open_meteo, "fetch_text", lambda _url: answer)
    provider = OpenMeteoProvider()
    with pytest.raises(FetchError, match=problem):
        provider.fetch(REQUEST, provider.plan(REQUEST))


def test_values_must_pair_up_with_times():
    payload = {"hourly": {"time": ["2026-06-01T00:00"], "temperature_2m": [1.0, 2.0]}}
    with pytest.raises(FetchError, match="2 values of temperature_2m for 1 times"):
        open_meteo.parse_payload(payload)


def test_unreadable_times_are_named():
    with pytest.raises(FetchError, match="times fencelens cannot read"):
        open_meteo.parse_payload({"hourly": {"time": ["soon"]}})


def test_variables_the_service_leaves_out_stay_empty():
    table = open_meteo.parse_payload(
        {"hourly": {"time": ["2026-06-01T00:00"], "temperature_2m": [1.0]}}
    )
    assert table["air_temp"].tolist() == [1.0]
    assert table["sunshine"].isna().all()


def test_dates_after_the_archive_are_not_asked_for():
    now = pd.Timestamp.now(tz="UTC")
    request = WeatherRequest(REQUEST.site, now - pd.Timedelta(days=30), now)
    query = parse_qs(urlsplit(OpenMeteoProvider().plan(request).urls[0]).query)
    newest = (now.floor("D") - pd.Timedelta(days=open_meteo.ARCHIVE_LAG_DAYS)).strftime("%Y-%m-%d")
    assert query["end_date"] == [newest]


def test_a_period_entirely_after_the_archive_is_refused():
    now = pd.Timestamp.now(tz="UTC")
    request = WeatherRequest(REQUEST.site, now - pd.Timedelta(days=1), now)
    with pytest.raises(FetchError, match="no reanalysis yet"):
        OpenMeteoProvider().plan(request)


def test_conflicting_repeated_hours_are_refused(monkeypatch):
    payload = json.loads(json.dumps(PAYLOAD))
    hourly = payload["hourly"]
    for name in hourly:
        hourly[name] = [*hourly[name][:2], hourly[name][1]]
    hourly["time"][2] = hourly["time"][1]
    hourly["temperature_2m"][2] = 99.0
    monkeypatch.setattr(open_meteo, "fetch_text", lambda _url: json.dumps(payload))
    provider = OpenMeteoProvider()
    with pytest.raises(FetchError, match="1 times twice"):
        provider.fetch(REQUEST, provider.plan(REQUEST))
