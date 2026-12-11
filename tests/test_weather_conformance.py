# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_weather_conformance                            ║
# ║  « every provider, same promises »                               ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Hand-over, source, privacy and errors for                       ║
# ║  each entry of ONLINE_PROVIDERS.                                 ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Every online provider: valid hand-over, full source, nothing fine sent, clean errors.

A new provider adds its fake service to ``FAKES``; the tests then run for it.
"""

from __future__ import annotations

import json

import pandas as pd
import pytest

from fake_dwd import FakeDwd
from fencelens.errors import FetchError
from fencelens.model.series_checks import prepare_weather
from fencelens.model.site import SiteInfo
from fencelens.weather import ONLINE_PROVIDERS, dwd, open_meteo
from fencelens.weather.base import WeatherRequest

# Finer than the 0.1° that may be sent, so a leak shows in the URLs.
CENTRE = (50.0412, 10.0337)
REQUEST = WeatherRequest(
    SiteInfo("Demo", "Europe/Berlin", CENTRE),
    pd.Timestamp("2026-06-01T08:00Z"),
    pd.Timestamp("2026-06-01T20:00Z"),
)
BROKEN = b"<html>maintenance</html>"


def fake_dwd(monkeypatch, is_broken: bool) -> list[str]:
    fake = FakeDwd()
    if is_broken:
        fake.files = dict.fromkeys(fake.files, BROKEN)
    monkeypatch.setattr(dwd, "fetch_bytes", fake.fetch_bytes)
    monkeypatch.setattr(dwd, "fetch_text", fake.fetch_text)
    return fake.requested


def fake_open_meteo(monkeypatch, is_broken: bool) -> list[str]:
    hours = [f"2026-06-01T{hour:02d}:00" for hour in range(24)]
    names = open_meteo.VARIABLES
    payload = {
        "latitude": 50.0,
        "longitude": 10.0,
        "hourly": {"time": hours, **{name: [1.0] * len(hours) for name in names}},
    }
    payload["hourly"]["surface_pressure"] = [1000.0] * len(hours)
    requested = []

    def answer(url: str) -> str:
        requested.append(url)
        return BROKEN.decode() if is_broken else json.dumps(payload)

    monkeypatch.setattr(open_meteo, "fetch_text", answer)
    return requested


FAKES = {"dwd": fake_dwd, "open-meteo": fake_open_meteo}


def fetch(name):
    provider = ONLINE_PROVIDERS[name].build({})
    plan = provider.plan(REQUEST)
    return plan, provider.fetch(REQUEST, plan)


def test_every_provider_has_a_fake_service():
    assert set(FAKES) == set(ONLINE_PROVIDERS)


@pytest.mark.parametrize("name", list(ONLINE_PROVIDERS))
def test_output_passes_the_hand_over_and_the_shared_checks(monkeypatch, name):
    FAKES[name](monkeypatch, is_broken=False)
    plan, bundle = fetch(name)
    series = prepare_weather(bundle, (REQUEST.start, REQUEST.end))
    source = series.bundle.source
    assert source.label and source.licence and source.attribution
    assert source.request == "\n".join(plan.sent)
    assert source.distance_km is not None
    assert series.report.row_counts["series_rows"] > 0


@pytest.mark.parametrize("name", list(ONLINE_PROVIDERS))
def test_no_request_holds_a_position_finer_than_a_tenth_of_a_degree(monkeypatch, name):
    requested = FAKES[name](monkeypatch, is_broken=False)
    fetch(name)
    assert requested
    for url in requested:
        assert f"{CENTRE[0]:.2f}" not in url and f"{CENTRE[1]:.2f}" not in url


@pytest.mark.parametrize("name", list(ONLINE_PROVIDERS))
def test_a_broken_answer_is_a_fetch_error(monkeypatch, name):
    FAKES[name](monkeypatch, is_broken=True)
    with pytest.raises(FetchError):
        fetch(name)
