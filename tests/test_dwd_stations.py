# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_dwd_stations                                   ║
# ║  « nearest station that covers the period »                      ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Station-list parsing and the local choice.                      ║
# ╚══════════════════════════════════════════════════════════════════╝
"""DWD station lists: parsing and the local choice of a station."""

from __future__ import annotations

import pandas as pd
import pytest

from fake_dwd import CENTRE, station_list
from fencelens.errors import FetchError
from fencelens.weather.dwd_stations import (
    Station,
    choose_station,
    find_station,
    parse_station_list,
)

SUMMER = (pd.Timestamp("2026-06-01", tz="UTC"), pd.Timestamp("2026-06-03", tz="UTC"))


@pytest.fixture
def stations():
    return parse_station_list(station_list("TU").decode("latin-1"))


def test_header_lines_are_skipped_and_rows_parsed(stations):
    assert [s.station_id for s in stations] == ["00001", "00003"]
    first = stations[0]
    assert (first.name, first.lat, first.lon) == ("Musterdorf", 50.01, 10.01)
    assert first.end == pd.Timestamp("2027-01-01", tz="UTC")


def test_names_with_umlauts_survive_latin_1():
    names = [s.name for s in parse_station_list(station_list("SOLAR").decode("latin-1"))]
    assert names == ["Höhenberg"]


def test_a_station_covering_the_period_beats_a_nearer_closed_one(stations):
    station, distance = choose_station(stations, CENTRE, SUMMER)
    assert station.station_id == "00001"
    assert distance == pytest.approx(1.33, abs=0.05)


def test_the_longest_overlap_wins_when_none_covers_all(stations):
    period = (pd.Timestamp("2020-06-01", tz="UTC"), pd.Timestamp("2027-06-01", tz="UTC"))
    station, _ = choose_station(stations, CENTRE, period)
    assert station.station_id == "00001"


def test_no_station_in_the_period_is_an_error(stations):
    period = (pd.Timestamp("1950-01-01", tz="UTC"), pd.Timestamp("1950-02-01", tz="UTC"))
    with pytest.raises(FetchError, match="no DWD station"):
        choose_station(stations, CENTRE, period)


def test_an_empty_list_is_an_error():
    with pytest.raises(FetchError, match="no DWD station"):
        choose_station([], CENTRE, SUMMER)


def test_station_ids_match_with_or_without_leading_zeros(stations):
    assert find_station(stations, "1").station_id == "00001"
    assert find_station(stations, "00099") is None


def test_a_near_station_missing_one_day_beats_a_far_complete_one():
    period = (pd.Timestamp("2026-05-01", tz="UTC"), pd.Timestamp("2026-09-01", tz="UTC"))
    near = Station("00010", "Near", 50.01, 10.0, pd.Timestamp("2026-05-02", tz="UTC"), period[1])
    far = Station("00020", "Far", 52.0, 10.0, pd.Timestamp("2000-01-01", tz="UTC"), period[1])
    station, _ = choose_station([far, near], CENTRE, period)
    assert station.station_id == "00010"


def test_without_enough_coverage_the_longest_overlap_wins():
    period = (pd.Timestamp("2026-05-01", tz="UTC"), pd.Timestamp("2026-09-01", tz="UTC"))
    near = Station("00010", "Near", 50.01, 10.0, pd.Timestamp("2026-08-01", tz="UTC"), period[1])
    far = Station("00020", "Far", 52.0, 10.0, pd.Timestamp("2026-06-01", tz="UTC"), period[1])
    station, _ = choose_station([near, far], CENTRE, period)
    assert station.station_id == "00020"
