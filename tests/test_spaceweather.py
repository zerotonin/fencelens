# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_spaceweather                                   ║
# ║  « web and files agree »                                         ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  GFZ requests, Kp holding, file layouts                          ║
# ║  and their errors.                                               ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Space weather: GFZ online (faked) and files give the same table."""

from __future__ import annotations

import json
from urllib.parse import parse_qs, urlsplit

import pandas as pd
import pytest

from fencelens.errors import FetchError, ImportFormatError
from fencelens.model.series import SPACE_WEATHER_COLUMNS
from fencelens.spaceweather import gfz
from fencelens.spaceweather.files import read_space_weather_files
from fencelens.spaceweather.gfz import GfzProvider
from fencelens.spaceweather.gfz_format import parse_index
from series_data import GFZ_PAYLOADS, write_gfz_files

PERIOD = (pd.Timestamp("2024-07-25T08:00Z"), pd.Timestamp("2024-07-25T09:00Z"))


@pytest.fixture
def online(monkeypatch):
    sent = []

    def fake_fetch_text(url):
        sent.append(url)
        index = parse_qs(urlsplit(url).query)["index"][0]
        return json.dumps(GFZ_PAYLOADS[index])

    monkeypatch.setattr(gfz, "fetch_text", fake_fetch_text)
    return sent


def test_only_the_period_is_sent(online):
    provider = GfzProvider()
    provider.fetch(provider.plan(PERIOD))
    assert len(online) == 3
    for url in online:
        query = parse_qs(urlsplit(url).query)
        assert set(query) == {"start", "end", "index"}
        assert (query["start"], query["end"]) == (
            ["2024-07-25T00:00:00Z"],
            ["2024-07-26T00:00:00Z"],
        )


def test_kp_is_held_for_three_hours_and_minus_one_is_missing(online):
    provider = GfzProvider()
    table = provider.fetch(provider.plan(PERIOD)).table
    assert tuple(table.columns) == SPACE_WEATHER_COLUMNS
    assert len(table) == 14
    assert pd.isna(table.loc[1, "hp30"])
    assert table["kp"].tolist()[:6] == [1.333] * 6
    assert table["kp"].tolist()[6:12] == [2.0] * 6
    assert table["kp"].isna().tolist()[12:] == [True, True]


def test_an_answer_without_its_index_is_named(online, monkeypatch):
    monkeypatch.setattr(gfz, "fetch_text", lambda _url: json.dumps({"datetime": []}))
    provider = GfzProvider()
    with pytest.raises(FetchError, match="no Hp30 values"):
        provider.fetch(provider.plan(PERIOD))


def test_saved_gfz_files_give_the_same_table_as_online(online, tmp_path):
    provider = GfzProvider()
    from_web = provider.fetch(provider.plan(PERIOD))
    from_files = read_space_weather_files(write_gfz_files(tmp_path))
    pd.testing.assert_frame_equal(from_files.table, from_web.table)
    assert from_files.source.licence == from_web.source.licence


def test_a_missing_index_file_is_named(tmp_path):
    paths = write_gfz_files(tmp_path, {k: v for k, v in GFZ_PAYLOADS.items() if k != "Kp"})
    with pytest.raises(ImportFormatError, match=r"\['Kp'\] are missing"):
        read_space_weather_files(paths)


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        ("not json", "cannot be read as JSON"),
        ("[1, 2]", "not a GFZ index file"),
        ('{"x": 1}', "not a GFZ index file"),
    ],
)
def test_files_that_are_not_gfz_files_are_named(tmp_path, text, problem):
    path = tmp_path / "other.json"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ImportFormatError, match=f"other.json.*{problem}"):
        read_space_weather_files([path])


def test_a_csv_may_hold_only_hp30(tmp_path):
    path = tmp_path / "sw.csv"
    path.write_text(
        "time,hp30\n2024-07-25T00:00:00Z,2.0\n2024-07-25T00:30:00+00:00,\n", encoding="utf-8"
    )
    bundle = read_space_weather_files([path])
    assert bundle.table["hp30"].tolist()[0] == 2.0
    assert bundle.table[["ap30", "kp"]].isna().all().all()
    assert bundle.source.licence.startswith("unknown")


def test_a_csv_without_hp30_is_refused(tmp_path):
    path = tmp_path / "sw.csv"
    path.write_text("time,kp\n2024-07-25T00:00:00Z,2.0\n", encoding="utf-8")
    with pytest.raises(ImportFormatError, match="'time' and 'hp30'"):
        read_space_weather_files([path])


@pytest.mark.parametrize(
    ("answer", "problem"),
    [
        ("<html>busy</html>", "Hp30 answer cannot be read"),
        ('{"datetime": [], "Hp30": []}', "no Hp30 values"),
        ('{"datetime": ["2024-07-25T00:00:00Z"], "Hp30": [1, 2]}', "2 Hp30 values for 1 times"),
    ],
)
def test_broken_gfz_answers_end_in_a_message(monkeypatch, answer, problem):
    monkeypatch.setattr(gfz, "fetch_text", lambda _url: answer)
    provider = GfzProvider()
    with pytest.raises(FetchError, match=problem):
        provider.fetch(provider.plan(PERIOD))


def test_a_malformed_gfz_file_is_named(tmp_path):
    payloads = {**GFZ_PAYLOADS, "Kp": {"datetime": ["2024-07-25T00:00:00Z"], "Kp": [1, 2]}}
    with pytest.raises(ImportFormatError, match="gfz_Kp.json.*2 Kp values for 1 times"):
        read_space_weather_files(write_gfz_files(tmp_path, payloads))


def test_repeated_csv_times_keep_the_first_and_are_reported(tmp_path):
    path = tmp_path / "sw.csv"
    path.write_text(
        "time,hp30\n2024-07-25T00:30:00Z,3\n2024-07-25T00:00:00Z,1\n2024-07-25T00:00:00Z,2\n",
        encoding="utf-8",
    )
    bundle = read_space_weather_files([path])
    assert bundle.table["hp30"].tolist() == [1.0, 3.0]
    assert [(f.code, f.count) for f in bundle.findings] == [("conflicting_times", 1)]


def test_identical_gfz_repeats_are_dropped_and_conflicting_ones_refused(monkeypatch):
    times = ["2024-07-25T00:00:00Z", "2024-07-25T00:00:00Z", "2024-07-25T00:30:00Z"]
    same = {"Hp30": {"datetime": times, "Hp30": [1, 1, 2]}}
    clash = {"Hp30": {"datetime": times, "Hp30": [1, 3, 2]}}
    assert parse_index(same["Hp30"], "Hp30")["hp30"].tolist() == [1.0, 2.0]
    with pytest.raises(ValueError, match="1 Hp30 times appear twice"):
        parse_index(clash["Hp30"], "Hp30")
