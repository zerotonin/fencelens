# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_importer_eshepherd_atb                         ║
# ║  « minutes, counts, no fences »                                  ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Ear tags, counted cues, parcel names.                           ║
# ╚══════════════════════════════════════════════════════════════════╝
"""ATB eShepherd merge quirks; the general importer checks are in the conformance tests."""

from __future__ import annotations

import pandas as pd
import pytest

from conftest import vendor_files
from fencelens.errors import ImportFormatError
from fencelens.importers import detect_importer
from fencelens.importers.cleanup import clean_bundle
from fencelens.importers.pipeline import ImportRequest, run_import
from fencelens.importers.vendors.eshepherd_atb import EShepherdAtbImporter
from fencelens.model.site import SiteInfo


@pytest.fixture
def merge_path():
    return vendor_files("eshepherd_atb")[0]


@pytest.fixture
def bundle(merge_path):
    return EShepherdAtbImporter().read([merge_path])


@pytest.fixture
def merge_copy(tmp_path, merge_path):
    copy = tmp_path / merge_path.name
    copy.write_text(merge_path.read_text(encoding="utf-8"), encoding="utf-8")
    return copy


def replace_in(path, old, new):
    text = path.read_text(encoding="utf-8")
    assert old in text, old
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def test_animals_are_ear_tags_with_their_neckbands(bundle):
    animals = bundle.animals.set_index("animal")["collar_id"]
    assert animals.to_dict() == {"DE0000000001": "100000001", "DE0000000002": "100000002"}


def test_times_come_from_the_utc_column_not_the_local_one(bundle):
    assert str(bundle.fixes["time"].min()) == "2026-06-01 08:00:00+00:00"


def test_minutes_with_cues_become_counted_events(bundle):
    events = bundle.cue_events.sort_values(["animal", "time", "kind"])
    rows = list(zip(events["animal"], events["kind"], events["n_cues"], strict=True))
    assert rows == [
        ("DE0000000001", "sound", 2),
        ("DE0000000001", "pulse", 1),
        ("DE0000000001", "sound", 1),
        ("DE0000000002", "sound", 3),
    ]
    assert set(bundle.cue_events["fence_name"]) == {"Parcel A"}


def test_the_file_has_no_fences(bundle):
    assert bundle.fences.empty
    assert bundle.fence_rings.empty


def test_the_parcel_change_duplicate_and_null_island_are_cleaned(bundle):
    findings = {finding.code: finding.count for finding in clean_bundle(bundle).findings}
    assert findings["duplicate_fixes"] == 1
    assert findings["invalid_positions"] == 1
    assert "unknown_fence_names" not in findings


def test_only_one_file_is_read_at_a_time(merge_path, merge_copy):
    with pytest.raises(ImportFormatError, match="second merge file"):
        EShepherdAtbImporter().read([merge_path, merge_copy])


def test_a_fractional_cue_count_names_the_row(merge_copy):
    replace_in(merge_copy, ",2.0,", ",2.5,")
    with pytest.raises(
        ImportFormatError, match="row 3: '2.5' in 'Audio_Stimulus_Distinctive' is not a count"
    ):
        EShepherdAtbImporter().read([merge_copy])


def test_a_missing_column_is_named(merge_copy):
    replace_in(merge_copy, "Neckband_Number", "Neckband")
    with pytest.raises(ImportFormatError, match="lacks the columns \\['Neckband_Number'\\]"):
        EShepherdAtbImporter().read([merge_copy])


def test_a_row_without_an_animal_is_refused(merge_copy):
    replace_in(merge_copy, "DE0000000002", "")
    with pytest.raises(ImportFormatError, match="row 8: empty cell in 'LOM_X'"):
        EShepherdAtbImporter().read([merge_copy])


def test_repeated_minutes_count_their_cues_once(merge_copy):
    lines = merge_copy.read_text(encoding="utf-8").splitlines()
    minute = lines[2]
    at_null_island = minute.replace("50.0002", "0.0").replace("10.0002", "0.0")
    in_parcel_b = minute.replace("Parcel A", "Parcel B")
    merge_copy.write_text("\n".join([*lines, at_null_island, in_parcel_b]) + "\n", encoding="utf-8")
    cleaned = clean_bundle(EShepherdAtbImporter().read([merge_copy])).bundle
    assert cleaned.cue_events.groupby("kind")["n_cues"].sum().to_dict() == {"pulse": 1, "sound": 6}
    assert cleaned.cue_events["lat"].notna().all()


def test_a_renamed_column_is_named_after_detection(merge_copy):
    replace_in(merge_copy, "Unix_Timestamp", "Unix_Time")
    with pytest.raises(ImportFormatError, match="lacks the columns \\['Unix_Timestamp'\\]"):
        detect_importer([merge_copy]).read([merge_copy])


def test_a_header_only_file_has_no_positions(merge_copy):
    header = merge_copy.read_text(encoding="utf-8").splitlines()[0]
    merge_copy.write_text(header + "\n", encoding="utf-8")
    with pytest.raises(ImportFormatError, match="hold no positions"):
        run_import(ImportRequest([merge_copy], SiteInfo("Demo", "Europe/Berlin")))


def test_a_negative_count_is_a_counter_reset_read_as_zero(merge_copy):
    frame = pd.read_csv(merge_copy, dtype=str, keep_default_na=False)
    frame.loc[2, "Audio_Stimulus_Distinctive"] = "-37.0"
    frame.to_csv(merge_copy, index=False)
    bundle = EShepherdAtbImporter().read([merge_copy])
    assert bundle.cue_events.groupby("kind")["n_cues"].sum().to_dict() == {"pulse": 1, "sound": 5}
    assert [(finding.code, finding.count) for finding in bundle.findings] == [("counter_resets", 1)]


def test_an_empty_parcel_name_is_missing(merge_copy):
    text = merge_copy.read_text(encoding="utf-8").replace("Parcel A", "")
    merge_copy.write_text(text, encoding="utf-8")
    bundle = EShepherdAtbImporter().read([merge_copy])
    assert bundle.cue_events["fence_name"].isna().any()
