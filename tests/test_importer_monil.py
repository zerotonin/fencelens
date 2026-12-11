# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_importer_monil                                 ║
# ║  « the vendor's quirks »                                         ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Leading zeros, epulse, rings, refusals.                         ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Monil quirks; the general importer checks are in the conformance tests."""

from __future__ import annotations

import pytest

from conftest import vendor_files
from fencelens.errors import ImportFormatError
from fencelens.importers import detect_importer
from fencelens.importers.vendors.monil import MonilImporter


@pytest.fixture
def monil_paths():
    return vendor_files("monil")


@pytest.fixture
def monil_copy(tmp_path, monil_paths):
    """Editable copies of the Monil fixture, keyed by file kind (gnss, events, fences)."""
    copies = {}
    for path in monil_paths:
        copy = tmp_path / path.name
        copy.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
        copies[path.stem.removeprefix("demo_")] = copy
    return copies


@pytest.fixture
def bundle(monil_paths):
    return MonilImporter().read(monil_paths)


def read(copies):
    return MonilImporter().read(list(copies.values()))


def replace_in(path, old, new):
    text = path.read_text(encoding="utf-8")
    assert old in text, old
    path.write_text(text.replace(old, new), encoding="utf-8")


def test_animal_ids_keep_leading_zeros_and_event_only_animals_have_no_collar(bundle):
    animals = bundle.animals.set_index("animal")["collar_id"]
    assert animals["000123"] == "c-1"
    assert animals.isna()["777777"]


def test_epulse_becomes_pulse(bundle):
    assert set(bundle.cue_events["kind"]) == {"sound", "pulse", "escape"}


def test_trailing_spaces_are_removed_from_fence_names_and_merges_reported(bundle):
    assert "Weide 1" in set(bundle.cue_events["fence_name"])
    assert set(bundle.fences["name"]) == {"Weide 1", "Weide 2"}
    (merged,) = bundle.findings
    assert merged.code == "merged_fence_names"
    assert merged.examples == ({"name": "Weide 1", "variants": 2},)


def test_rings_are_split_by_type_and_ordered_by_point_seq(bundle):
    rings = bundle.fence_rings.set_index(["fence", "kind", "ring_no"])["coordinates"]
    assert ("f-1", "exclusion", 1) in rings.index
    second_version = rings[("f-2", "border", 0)]
    assert second_version[0] == second_version[-1] == (9.999, 49.999)
    assert second_version[1] == (10.002, 49.999)


def test_detect_scores_the_share_of_monil_files(monil_paths, tmp_path):
    other = tmp_path / "other.csv"
    other.write_text("a,b\n1,2\n", encoding="utf-8")
    importer = MonilImporter()
    assert importer.detect(monil_paths) == 1.0
    assert importer.detect([*monil_paths, other]) == 0.75
    assert importer.detect([]) == 0.0


def test_a_missing_file_kind_is_named(monil_paths):
    with pytest.raises(ImportFormatError, match="lacks the fences file"):
        MonilImporter().read([path for path in monil_paths if "fences" not in path.name])


def test_two_files_of_one_kind_are_refused(monil_copy, tmp_path):
    second = tmp_path / "second_gnss.csv"
    second.write_text(monil_copy["gnss"].read_text(encoding="utf-8"), encoding="utf-8")
    with pytest.raises(ImportFormatError, match="second gnss file"):
        MonilImporter().read([*monil_copy.values(), second])


def test_a_foreign_file_next_to_monil_files_is_named(monil_copy, tmp_path):
    other = tmp_path / "notes.csv"
    other.write_text("a,b\n", encoding="utf-8")
    with pytest.raises(ImportFormatError, match="notes.csv: not a Monil"):
        detect_importer([*monil_copy.values(), other])


def test_a_renamed_column_is_named_by_the_closest_file_kind(monil_copy):
    replace_in(monil_copy["gnss"], "last_longitude_deg", "longitude_deg")
    with pytest.raises(
        ImportFormatError,
        match="demo_gnss.csv: .*as a gnss file it lacks the columns \\['last_longitude_deg'\\]",
    ):
        paths = list(monil_copy.values())
        detect_importer(paths).read(paths)


def test_spaces_around_header_names_are_tolerated(monil_copy):
    replace_in(monil_copy["gnss"], "time,device_id,short_id", "time, device_id , short_id")
    assert len(read(monil_copy).fixes) == 12


def test_a_collar_swap_is_refused(monil_copy):
    replace_in(monil_copy["gnss"], "2026-06-01T10:05:00.000Z,c-1", "2026-06-01T10:05:00.000Z,c-9")
    with pytest.raises(ImportFormatError, match="animal 000123 wore several collars"):
        read(monil_copy)


def test_errors_quote_the_column_as_written_in_the_file(monil_copy):
    replace_in(monil_copy["events"], "50.0005,10.0005", '50.0005,"10,0005"')
    with pytest.raises(ImportFormatError, match="row 4: '10,0005' in 'Longitude \\(deg\\)'"):
        read(monil_copy)


def test_a_time_without_zone_says_so(monil_copy):
    replace_in(monil_copy["gnss"], "2026-06-01T10:05:00.000Z", "2026-06-01T10:05:00.000")
    with pytest.raises(ImportFormatError, match="row 3: time .* in 'time' has no time zone"):
        read(monil_copy)


def test_unknown_event_type_names_file_and_row(monil_copy):
    replace_in(monil_copy["events"], ",escape,", ",zap,")
    with pytest.raises(
        ImportFormatError, match="demo_events.csv, row 4: unknown word 'zap' in 'Event Type'"
    ):
        read(monil_copy)


def test_unknown_fence_type_is_named(monil_copy):
    replace_in(monil_copy["fences"], "exclusion_zone_1", "keep_out")
    with pytest.raises(ImportFormatError, match="row 7: unknown fence type 'keep_out' in 'type'"):
        read(monil_copy)


def test_fence_types_with_spaces_are_tolerated(monil_copy):
    replace_in(monil_copy["fences"], "f-3,Weide 2,border,", "f-3,Weide 2,border ,")
    assert len(read(monil_copy).fence_rings) == 4


def test_a_fence_version_with_two_names_is_refused(monil_copy):
    replace_in(monil_copy["fences"], "f-3,Weide 2,border,1", "f-3,Weide 9,border,1")
    with pytest.raises(ImportFormatError, match="fence_id f-3 has several names"):
        read(monil_copy)


@pytest.mark.parametrize(
    ("old", "new", "column"),
    [
        ("border,3,10.004,50.001", "border,3,10.004,", "latitude"),
        ("border,3,10.004,50.001", "border,,10.004,50.001", "point_seq"),
    ],
)
def test_a_fence_corner_with_an_empty_cell_is_refused(monil_copy, old, new, column):
    replace_in(monil_copy["fences"], old, new)
    with pytest.raises(
        ImportFormatError, match=f"demo_fences.csv, row 18: empty cell in '{column}'"
    ):
        read(monil_copy)


def test_a_ring_with_too_few_points_is_refused(monil_copy):
    text = monil_copy["fences"].read_text(encoding="utf-8")
    lines = [line for line in text.splitlines() if not line.startswith("f-3,Weide 2,border,4")]
    monil_copy["fences"].write_text("\n".join(lines) + "\n", encoding="utf-8")
    with pytest.raises(ImportFormatError, match="demo_fences.csv: ring 'border' of fence 'f-3'"):
        read(monil_copy)


@pytest.mark.parametrize(
    ("kind", "old", "column"),
    [("gnss", ",c-1,000123,", "short_id"), ("events", "\n000123,", "Short ID")],
)
def test_rows_without_an_animal_are_refused(monil_copy, kind, old, column):
    text = monil_copy[kind].read_text(encoding="utf-8")
    monil_copy[kind].write_text(text.replace(old, old.replace("000123", ""), 1), encoding="utf-8")
    with pytest.raises(ImportFormatError, match=f"empty cell in '{column}'"):
        read(monil_copy)


def test_an_infinite_fence_corner_is_refused(monil_copy):
    replace_in(monil_copy["fences"], "f-3,Weide 2,border,2,10.004,", "f-3,Weide 2,border,2,inf,")
    with pytest.raises(ImportFormatError, match="fence 'f-3' has missing or impossible"):
        read(monil_copy)
