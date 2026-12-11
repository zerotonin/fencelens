# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_importer_acme                                  ║
# ║  « beep, zap, Berlin wall clock »                                ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Acme quirks: words, local times, collars.                       ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Acme quirks; the general importer checks are in the conformance tests."""

from __future__ import annotations

import pytest

from acme import AcmeImporter
from conftest import VENDOR_FIXTURES, vendor_files
from fencelens.errors import ImportFormatError

FIXTURE = VENDOR_FIXTURES / "acme"


@pytest.fixture
def bundle():
    return AcmeImporter().read(vendor_files("acme"))


@pytest.fixture
def events_copy(tmp_path):
    copy = tmp_path / "acme_events.csv"
    copy.write_text((FIXTURE / "acme_events.csv").read_text(encoding="utf-8"), encoding="utf-8")
    return copy


def test_local_berlin_times_become_utc(bundle):
    assert str(bundle.fixes["time"].min()) == "2026-05-31 21:57:00+00:00"
    assert str(bundle.fixes["time"].max()) == "2026-05-31 22:00:00+00:00"


def test_beep_and_zap_are_single_sound_cues_and_pulses(bundle):
    events = bundle.cue_events.sort_values("time")
    assert events["kind"].tolist() == ["sound", "pulse", "sound"]
    assert events["n_cues"].tolist() == [1, 1, 1]


def test_zones_are_fence_names_and_an_empty_zone_is_missing(bundle):
    assert bundle.cue_events["fence_name"].isna().sum() == 1
    assert set(bundle.cue_events["fence_name"].dropna()) == {"North paddock"}


def test_tags_are_the_collars(bundle):
    assert bundle.animals.set_index("animal")["collar_id"].to_dict() == {
        "Daisy": "T-100",
        "Rosie": "T-200",
    }


def test_an_unknown_signal_word_names_the_row(tmp_path, events_copy):
    text = events_copy.read_text(encoding="utf-8").replace(",zap,", ",buzz,")
    events_copy.write_text(text, encoding="utf-8")
    with pytest.raises(ImportFormatError, match="row 3: unknown word 'buzz' in 'Signal'"):
        AcmeImporter().read([FIXTURE / "acme_positions.csv", events_copy])


def test_the_events_file_is_required():
    with pytest.raises(ImportFormatError, match="Acme export lacks the cue_events file"):
        AcmeImporter().read([FIXTURE / "acme_positions.csv"])
