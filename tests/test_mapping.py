# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_mapping                                        ║
# ║  « every mistake named »                                         ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Preset sections, keys, zones and cue words.                     ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Column-mapping presets: what is accepted and how errors name the key."""

from __future__ import annotations

import json

import pytest

from fencelens.errors import ImportFormatError
from fencelens.importers.mapping import load_mapping, parse_mapping
from fencelens.importers.parsing import LocalTimes

FIXES = {"columns": {"animal": "id", "time": "t", "lat": "y", "lon": "x"}}


def test_a_minimal_mapping_has_utc_times_and_no_events():
    mapping = parse_mapping({"fixes": FIXES})
    assert mapping.fixes.time_zone is None
    assert mapping.fixes.time_format is None
    assert mapping.cue_events is None


def test_local_times_carry_zone_and_format():
    section = {**FIXES, "time_zone": "Europe/Berlin", "time_format": "%d.%m.%Y %H:%M"}
    assert parse_mapping({"fixes": section}).fixes.local_times() == LocalTimes(
        "Europe/Berlin", "%d.%m.%Y %H:%M"
    )


@pytest.mark.parametrize(
    ("data", "message"),
    [
        ([], "needs a 'fixes' section"),
        ({"fixes": {"columns": {"animal": "id"}}}, "lacks columns for \\['lat', 'lon', 'time'\\]"),
        (
            {"fixes": {**FIXES, "columns": {**FIXES["columns"], "speed": "v"}}},
            "unknown columns \\['speed'\\]",
        ),
        ({"fixes": {**FIXES, "zone": "x"}}, "unknown keys \\['zone'\\]"),
        ({"fixes": {**FIXES, "time_zone": "Mars/Olympus"}}, "unknown time zone 'Mars/Olympus'"),
        (
            {"fixes": {**FIXES, "time_format": "%d.%m.%Y"}},
            "'time_format' without %z needs a 'time_zone'",
        ),
        (
            {"fixes": {**FIXES, "time_zone": "UTC", "time_format": "%d.%m.%Y %H:%M%z"}},
            "with %z needs no 'time_zone'",
        ),
        ({"name": "x", "fixes": FIXES, "cue_event": {}}, "unknown keys \\['cue_event'\\]"),
        ({"fixes": {**FIXES, "columns": {**FIXES["columns"], "lat": None}}}, "'lat' must be"),
        ({"fixes": {**FIXES, "words": {"Ton": "sound"}}}, "unknown keys \\['words'\\]"),
        ({"fixes": {**FIXES, "time_zone": 1}}, "'time_zone' must be text"),
        (
            {"fixes": FIXES, "cue_events": {"columns": {"animal": "id", "time": "t", "kind": "k"}}},
            "needs 'words'",
        ),
        (
            {
                "fixes": FIXES,
                "cue_events": {
                    "columns": {"animal": "id", "time": "t", "kind": "k"},
                    "words": {"z": "zap"},
                },
            },
            "unknown cue kinds \\['zap'\\]",
        ),
    ],
)
def test_mistakes_are_named(data, message):
    with pytest.raises(ValueError, match=message):
        parse_mapping(data)


def test_load_mapping_names_the_preset_file(tmp_path):
    path = tmp_path / "logger.json"
    path.write_text(json.dumps({"fixes": {"columns": {}}}), encoding="utf-8")
    with pytest.raises(ImportFormatError, match="logger.json: section 'fixes' lacks columns"):
        load_mapping(path)


def test_load_mapping_names_broken_json(tmp_path):
    path = tmp_path / "logger.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(ImportFormatError, match="logger.json: cannot read the column mapping"):
        load_mapping(path)
