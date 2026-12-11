# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_weather_dwd                                    ║
# ║  « what is sent and what comes back »                            ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Plan, privacy, units, merging and stand-in                      ║
# ║  stations against the fake server.                               ║
# ╚══════════════════════════════════════════════════════════════════╝
"""DWD provider against a fake server: plan, privacy, units, merging, stand-ins."""

from __future__ import annotations

import io
import math
import zipfile

import pandas as pd
import pytest

from fake_dwd import CENTRE, HEADERS, FakeDwd, product_zip
from fencelens.errors import FetchError
from fencelens.model.series import WEATHER_COLUMNS
from fencelens.model.site import SiteInfo
from fencelens.net import FetchPlan
from fencelens.weather import dwd
from fencelens.weather.base import WeatherRequest
from fencelens.weather.dwd import BASE_URL, PRODUCTS, DwdProvider

REQUEST = WeatherRequest(
    SiteInfo("Demo", "Europe/Berlin", CENTRE),
    pd.Timestamp("2026-06-01T08:00Z"),
    pd.Timestamp("2026-06-02T20:00Z"),
)


@pytest.fixture
def server(monkeypatch):
    fake = FakeDwd()
    monkeypatch.setattr(dwd, "fetch_bytes", fake.fetch_bytes)
    monkeypatch.setattr(dwd, "fetch_text", fake.fetch_text)
    return fake


def fetch(station_id=None):
    provider = DwdProvider(station_id)
    plan = provider.plan(REQUEST)
    return plan, provider.fetch(REQUEST, plan)


def test_plan_picks_the_nearest_covering_station_and_its_recent_files(server):
    plan, _ = fetch()
    assert plan.details.station.station_id == "00001"
    assert [url.rsplit("/", 1)[1] for url in plan.urls] == [
        "10minutenwerte_TU_00001_akt.zip",
        "10minutenwerte_wind_00001_akt.zip",
        "10minutenwerte_nieder_00001_akt.zip",
    ]
    assert "station 00001 (Musterdorf)" in plan.sent[1]


def test_nothing_about_the_site_is_sent(server):
    fetch()
    assert all(url.startswith(BASE_URL) for url in server.requested)
    assert not any("50.0" in url or "10.0" in url for url in server.requested)
    product_files = [url for url in server.requested if url.endswith(".zip")]
    assert all("_00001_" in url for url in product_files)


def test_products_are_merged_and_converted(server):
    _, bundle = fetch()
    table = bundle.table
    assert tuple(table.columns) == WEATHER_COLUMNS
    assert table["time"].tolist() == list(
        pd.date_range("2026-06-01", periods=3, freq="10min", tz="UTC")
    )
    assert table["air_temp"].tolist()[:2] == [14.5, 14.7]
    assert math.isnan(table.loc[1, "pressure"])
    assert math.isnan(table.loc[2, "wind_speed"])
    assert table["precipitation"].tolist() == [0.0, 0.2, 0.0]
    assert table["shortwave_radiation"].isna().all()


def test_source_names_station_distance_and_licence(server):
    _, bundle = fetch()
    source = bundle.source
    assert source.label == "DWD 00001 Musterdorf"
    assert source.station_id == "00001"
    assert source.distance_km == pytest.approx(1.33, abs=0.05)
    assert source.licence == "CC BY 4.0"
    assert "Deutscher Wetterdienst" in source.attribution


def test_lacking_products_name_the_nearest_station_that_has_them(server):
    _, bundle = fetch()
    (finding,) = bundle.findings
    assert finding.code == "station_lacks_variables"
    assert [e["variable"] for e in finding.examples] == ["shortwave_radiation", "sunshine"]
    assert finding.examples[0]["station"] == "00002 Höhenberg"
    assert finding.examples[0]["distance"] == pytest.approx(22.2, abs=0.2)


def test_a_given_station_may_have_only_some_products(server):
    plan, bundle = fetch("2")
    assert [url.rsplit("/", 1)[1] for url in plan.urls] == ["10minutenwerte_SOLAR_00002_akt.zip"]
    assert bundle.table["shortwave_radiation"].tolist() == pytest.approx([100.0] * 3)
    assert bundle.table["sunshine"].tolist() == pytest.approx([6.0] * 3)
    assert bundle.table["air_temp"].isna().all()
    lacking = [e["variable"] for e in bundle.findings[0].examples]
    assert lacking[:3] == ["air_temp", "rel_humidity", "pressure"]


def test_an_unknown_station_is_named(server):
    with pytest.raises(FetchError, match="no 10-minute station 00042"):
        DwdProvider("42").plan(REQUEST)


def test_a_closed_station_reports_nothing_in_the_period(server):
    with pytest.raises(FetchError, match="00003 reports nothing"):
        DwdProvider("3").plan(REQUEST)


def test_a_site_without_centre_is_refused(server):
    request = WeatherRequest(SiteInfo("Empty", "UTC"), REQUEST.start, REQUEST.end)
    with pytest.raises(FetchError, match="no centre"):
        DwdProvider().plan(request)


def test_historical_files_are_used_and_recent_skipped_when_they_cover_the_period(server):
    folder = f"{BASE_URL}/air_temperature"
    server.files[f"{folder}/historical/"] = (
        b'<a href="10minutenwerte_TU_00001_20200101_20261231_hist.zip">'
    )
    urls = dwd.list_station_files(PRODUCTS[0], "00001", REQUEST.padded_days())
    assert urls == [f"{folder}/historical/10minutenwerte_TU_00001_20200101_20261231_hist.zip"]
    assert f"{folder}/recent/" not in server.requested


def test_historical_values_win_over_recent_ones(server):
    old = product_zip("TU", ["1000.0;  10.0;  0;  50.0;  0"], ("202606010000",))
    new = product_zip("TU", ["1000.0;  20.0;  0;  50.0;  0"], ("202606010000",))
    server.files["h/10minutenwerte_TU_x.zip"] = old
    server.files["r/10minutenwerte_TU_x.zip"] = new
    table = dwd.load_product(
        PRODUCTS[0], ("h/10minutenwerte_TU_x.zip", "r/10minutenwerte_TU_x.zip")
    )
    assert table["air_temp"].tolist() == [10.0]


def test_times_before_2000_are_mez_and_shifted_to_utc():
    text = (
        HEADERS["TU"]
        + "\n1;199912312350;3;1000;5.0;0;50;0;eor\n1;200001010000;3;1000;5.0;0;50;0;eor"
    )
    table = dwd.parse_product_text(text, PRODUCTS[0])
    assert table["time"].tolist() == [
        pd.Timestamp("1999-12-31T22:50Z"),
        pd.Timestamp("2000-01-01T00:00Z"),
    ]


def test_an_archive_without_product_file_is_named():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("Metadaten.txt", "x")
    with pytest.raises(FetchError, match="solar holds no product file"):
        dwd.parse_product_zip(buffer.getvalue(), PRODUCTS[3])


TU_RECENT = f"{BASE_URL}/air_temperature/recent/10minutenwerte_TU_00001_akt.zip"


def test_a_renamed_dwd_column_names_file_and_column(server):
    good = product_zip("TU", ["1013.0;  14.5;  12.0;  80.0;  10.0"], ("202606010000",))
    renamed = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(good)) as source, zipfile.ZipFile(renamed, "w") as target:
        text = source.read("produkt_zehn_min_TU_00001.txt").decode("latin-1")
        target.writestr("produkt_x.txt", text.replace("TT_10", "TT_10N").encode("latin-1"))
    server.files[TU_RECENT] = renamed.getvalue()
    with pytest.raises(FetchError, match=r"TU_00001_akt.zip cannot be read \(columns \['TT_10'\]"):
        fetch()


def test_a_cut_off_download_is_named(server):
    server.files[TU_RECENT] = server.files[TU_RECENT][:50]
    with pytest.raises(FetchError, match="TU_00001_akt.zip is not a complete archive"):
        fetch()


def test_times_in_another_format_are_named(server):
    server.files[TU_RECENT] = product_zip(
        "TU", ["1013.0;  14.5;  12.0;  80.0;  10.0"], ("20260601000000",)
    )
    with pytest.raises(FetchError, match="'20260601000000' is not YYYYMMDDHHMM"):
        fetch()


def test_an_unreadable_station_list_is_not_mistaken_for_no_station(server):
    for url in list(server.files):
        if url.endswith("Beschreibung_Stationen.txt"):
            server.files[url] = b"<html>maintenance</html>"
    with pytest.raises(FetchError, match="station list .* cannot be read"):
        fetch()


def test_historical_files_named_otherwise_are_skipped(server):
    folder = f"{BASE_URL}/air_temperature"
    server.files[f"{folder}/historical/"] = b'<a href="10minutenwerte_TU_00001_hist_v2.zip">'
    urls = dwd.list_station_files(PRODUCTS[0], "00001", REQUEST.padded_days())
    assert urls == [f"{folder}/recent/10minutenwerte_TU_00001_akt.zip"]


def test_a_plan_from_elsewhere_is_a_bug():
    with pytest.raises(TypeError, match="not made by DwdProvider"):
        DwdProvider().fetch(REQUEST, FetchPlan((), ()))
