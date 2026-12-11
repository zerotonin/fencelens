# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_importer_generic_csv                           ║
# ║  « local times through a preset »                                ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Optional columns and file roles.                                ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Generic CSV through a preset: local times, optional columns, file roles."""

from __future__ import annotations

import pytest

from conftest import VENDOR_FIXTURES, vendor_files
from fencelens.errors import ImportFormatError
from fencelens.importers import build_mapped_importer
from fencelens.importers.mapping import load_mapping, parse_mapping
from fencelens.importers.vendors.generic_csv import GenericCsvImporter

FIXTURE = VENDOR_FIXTURES / "generic_csv"


@pytest.fixture
def importer():
    return GenericCsvImporter(load_mapping(FIXTURE / "mapping.json"))


@pytest.fixture
def bundle(importer):
    return importer.read(vendor_files("generic_csv"))


def test_local_summer_times_become_utc(bundle):
    assert str(bundle.fixes["time"].min()) == "2026-06-01 08:00:00+00:00"


def test_empty_counts_mean_one_cue_and_empty_fence_names_are_missing(bundle):
    events = bundle.cue_events.set_index(["animal", "kind"])
    assert events.loc[("K-01", "sound"), "n_cues"] == 2
    assert events.loc[("K-01", "pulse"), "n_cues"] == 1
    assert events["fence_name"].isna().sum() == 1


def test_collars_are_optional(tmp_path):
    path = tmp_path / "pos.csv"
    path.write_text("id,t,y,x\na,2026-06-01T08:00:00Z,50.0,10.0\n", encoding="utf-8")
    mapping = parse_mapping(
        {"fixes": {"columns": {"animal": "id", "time": "t", "lat": "y", "lon": "x"}}}
    )
    bundle = GenericCsvImporter(mapping).read([path])
    assert bundle.animals["collar_id"].isna().all()
    assert bundle.cue_events.empty


def test_the_positions_file_is_required(importer):
    with pytest.raises(ImportFormatError, match="lacks the fixes file"):
        importer.read([FIXTURE / "signale.csv"])


def test_a_file_without_the_mapped_columns_is_named(importer, tmp_path):
    other = tmp_path / "notes.csv"
    other.write_text("a,b\n", encoding="utf-8")
    with pytest.raises(ImportFormatError, match="notes.csv: not a column-mapping file"):
        importer.read([*vendor_files("generic_csv"), other])


def test_a_second_positions_file_is_refused(importer, tmp_path):
    copy = tmp_path / "more.csv"
    copy.write_text((FIXTURE / "positionen.csv").read_text(encoding="utf-8"), encoding="utf-8")
    with pytest.raises(ImportFormatError, match="more.csv: second fixes file"):
        importer.read([*vendor_files("generic_csv"), copy])


POSITIONS = {"animal": "id", "time": "t", "lat": "y", "lon": "x"}
CUES = {"animal": "id", "time": "t", "kind": "signal"}
WORDS = {"beep": "sound"}


def mapped_importer(events_columns=None):
    data = {"fixes": {"columns": POSITIONS}}
    if events_columns:
        data["cue_events"] = {"columns": events_columns, "words": WORDS}
    return GenericCsvImporter(parse_mapping(data))


def write(path, text):
    path.write_text(text, encoding="utf-8")
    return path


def test_a_combined_file_gives_positions_and_cue_events(tmp_path):
    path = write(
        tmp_path / "log.csv",
        "id,t,y,x,signal\n"
        "a,2026-06-01T08:00:00Z,50.0,10.0,\n"
        "a,2026-06-01T08:01:00Z,50.1,10.1,beep\n",
    )
    bundle = mapped_importer(CUES).read([path])
    assert len(bundle.fixes) == 2
    assert bundle.cue_events["kind"].tolist() == ["sound"]
    assert [source.name for source in bundle.source_files] == ["log.csv"]


def test_an_events_file_with_position_columns_is_an_events_file(tmp_path):
    positions = write(tmp_path / "pos.csv", "id,t,y,x\na,2026-06-01T08:00:00Z,50.0,10.0\n")
    events = write(tmp_path / "ev.csv", "id,t,y,x,signal\na,2026-06-01T08:00:00Z,50.0,10.0,beep\n")
    bundle = mapped_importer({**CUES, "lat": "y", "lon": "x"}).read([events, positions])
    assert len(bundle.fixes) == 1
    assert bundle.cue_events["lat"].tolist() == [50.0]


def test_an_events_file_with_a_wrong_column_names_what_is_missing(tmp_path):
    positions = write(tmp_path / "pos.csv", "id,t,y,x\na,2026-06-01T08:00:00Z,50.0,10.0\n")
    events = write(tmp_path / "ev.csv", "id,t,sigal\na,2026-06-01T08:00:00Z,beep\n")
    with pytest.raises(
        ImportFormatError, match="cue_events file it lacks the columns \\['signal'\\]"
    ):
        mapped_importer(CUES).read([positions, events])


def test_a_collar_given_in_some_rows_only_is_refused(tmp_path):
    path = write(
        tmp_path / "pos.csv",
        "id,t,y,x,c\na,2026-06-01T08:00:00Z,50.0,10.0,C1\na,2026-06-01T08:01:00Z,50.0,10.0,\n",
    )
    importer = GenericCsvImporter(
        parse_mapping({"fixes": {"columns": {**POSITIONS, "collar_id": "c"}}})
    )
    with pytest.raises(ImportFormatError, match="animal a has positions with and without a collar"):
        importer.read([path])


def test_zero_and_blank_counts(tmp_path):
    positions = write(tmp_path / "pos.csv", "id,t,y,x\na,2026-06-01T08:00:00Z,50.0,10.0\n")
    events = write(
        tmp_path / "ev.csv",
        "id,t,signal,n\na,2026-06-01T08:00:00Z,beep,0\na,2026-06-01T08:01:00Z,beep, \n",
    )
    bundle = mapped_importer({**CUES, "n_cues": "n"}).read([positions, events])
    assert bundle.cue_events["n_cues"].tolist() == [1]


def test_mapped_cue_events_without_a_file_are_named(tmp_path):
    path = write(
        tmp_path / "log.csv", "id,t,y,x,signalart\na,2026-06-01T08:00:00Z,50.0,10.0,beep\n"
    )
    with pytest.raises(
        ImportFormatError,
        match="cue_events file; log.csv comes closest but lacks the columns \\['signal'\\]",
    ):
        mapped_importer(CUES).read([path])


def test_autumn_times_are_placed_by_each_animals_order(tmp_path):
    rows = ["01:59", "02:30", "02:59", "02:00", "02:30", "03:00"]
    lines = [f"{animal},25.10.2026 {time},50.0,10.0" for animal in ("a", "b") for time in rows]
    path = write(tmp_path / "pos.csv", "id,t,y,x\n" + "\n".join(lines) + "\n")
    mapping = parse_mapping(
        {
            "fixes": {
                "columns": POSITIONS,
                "time_zone": "Europe/Berlin",
                "time_format": "%d.%m.%Y %H:%M",
            }
        }
    )
    times = GenericCsvImporter(mapping).read([path]).fixes["time"].dt.strftime("%H:%M")
    assert times.tolist()[:6] == ["23:59", "00:30", "00:59", "01:00", "01:30", "02:00"]


def test_the_mapped_importer_is_built_from_a_preset():
    assert build_mapped_importer(FIXTURE / "mapping.json").name == "generic_csv"
