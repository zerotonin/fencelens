# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_cleanup                                        ║
# ║  « removed versus reported »                                     ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Removals, findings and the site centre.                         ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Vendor-neutral clean-up: what is removed, what is only reported."""

from __future__ import annotations

import pandas as pd
import pytest

from bundles import at, build_bundle
from fencelens.constants import MAX_CUES_PER_ROW
from fencelens.i18n import TextCatalog
from fencelens.importers.cleanup import (
    clean_bundle,
    clean_cue_events,
    compute_site_centre,
    drop_impossible_fixes,
    find_high_cue_counts,
    is_plausible_position,
)
from fencelens.model.report import ValueFormatter, render_finding


@pytest.fixture
def result():
    return clean_bundle(build_bundle())


def findings_by_code(result):
    return {finding.code: finding for finding in result.findings}


def test_fixes_and_events_are_sorted_by_animal_and_time(result):
    for table in (result.bundle.fixes, result.bundle.cue_events):
        assert table.equals(table.sort_values(["animal", "time"], ignore_index=True))


def test_duplicates_and_impossible_positions_are_removed(result):
    findings = findings_by_code(result)
    assert findings["duplicate_fixes"].count == 1
    assert findings["invalid_positions"].count == 1
    assert findings["invalid_positions"].is_removal
    assert len(result.bundle.fixes) == 7
    assert not result.bundle.fixes.duplicated(["animal", "time"]).any()


def test_repeated_events_are_removed_and_impossible_event_positions_cleared(result):
    findings = findings_by_code(result)
    assert findings["duplicate_events"].count == 1
    assert findings["invalid_event_positions"].count == 1
    events = result.bundle.cue_events
    assert len(events) == 4
    assert events.loc[events["animal"] == "b", "lat"].isna().all()


def test_gaps_are_found_per_animal_only(result):
    gaps = findings_by_code(result)["fix_gaps"]
    assert gaps.count == 1
    assert gaps.examples == (
        {
            "animal": "a",
            "start_at": "2026-06-01T08:20:00.000+00:00",
            "end_at": "2026-06-01T11:20:00.000+00:00",
            "hours": 3.0,
        },
    )


def test_odd_but_possible_data_is_reported_and_kept(result):
    findings = findings_by_code(result)
    assert findings["sparse_animals"].examples[0] == {"animal": "c", "fixes": 0}
    assert findings["fixes_far_from_site"].count == 1
    assert findings["fixes_far_from_site"].examples[0]["animal"] == "b"
    assert findings["unknown_fence_names"].examples == ({"name": "Ghost", "events": 1},)
    assert findings["reused_fence_names"].examples == ({"name": "Weide 1", "versions": 2},)
    assert not any(findings[code].is_removal for code in ("fix_gaps", "fixes_far_from_site"))


def test_every_finding_reads_in_every_language(result):
    for language in ("en", "de"):
        texts = TextCatalog.load(language)
        values = ValueFormatter(texts, "Europe/Berlin")
        for finding in result.findings:
            assert str(finding.count) in render_finding(finding, texts, values)
            for example in finding.examples:
                texts.text(f"report.example.{finding.code}", **values.format(example))


def test_findings_without_cases_are_left_out():
    bundle = build_bundle()
    clean = bundle.replace(cue_events=bundle.cue_events[bundle.cue_events["fence_name"] != "Ghost"])
    assert "unknown_fence_names" not in findings_by_code(clean_bundle(clean))


def test_site_centre_is_the_median_of_border_centres(result):
    lat, lon = result.centre
    assert lat == pytest.approx(50.0)
    assert lon == pytest.approx(10.0)


def test_site_centre_falls_back_to_fixes_and_then_to_none(result):
    no_rings = result.bundle.fence_rings.iloc[0:0]
    assert compute_site_centre(no_rings, result.bundle.fixes) is not None
    assert compute_site_centre(no_rings, result.bundle.fixes.iloc[0:0]) is None


@pytest.mark.parametrize(
    ("lat", "lon", "expected"),
    [
        (50.0, 10.0, True),
        (0.0, 0.0, False),
        (91.0, 10.0, False),
        (50.0, None, False),
        (0.0, 10.0, True),
    ],
)
def test_plausible_positions(lat, lon, expected):
    result = is_plausible_position(pd.Series([lat], dtype=float), pd.Series([lon], dtype=float))
    assert result.iloc[0] == expected


def two_fixes(first, second):
    rows = [("a", at(0), *first), ("a", at(0), *second)]
    return pd.DataFrame(rows, columns=["animal", "time", "lat", "lon"])


def counts(findings):
    return {finding.code: finding.count for finding in findings}


def test_a_valid_copy_survives_an_invalid_duplicate():
    cleaned, findings = drop_impossible_fixes(two_fixes((0.0, 0.0), (50.0, 10.0)))
    assert cleaned[["lat", "lon"]].values.tolist() == [[50.0, 10.0]]
    assert counts(findings) == {
        "invalid_positions": 1,
        "duplicate_fixes": 0,
        "conflicting_fixes": 0,
    }


def test_two_invalid_copies_are_counted_as_invalid_only():
    cleaned, findings = drop_impossible_fixes(two_fixes((0.0, 0.0), (0.0, 0.0)))
    assert cleaned.empty
    assert counts(findings)["invalid_positions"] == 2


def test_copies_at_different_places_are_reported_as_conflicts():
    cleaned, findings = drop_impossible_fixes(two_fixes((50.0, 10.0), (50.1, 10.0)))
    assert len(cleaned) == 1
    assert counts(findings) == {
        "invalid_positions": 0,
        "duplicate_fixes": 0,
        "conflicting_fixes": 1,
    }
    assert findings[2].examples == ({"animal": "a", "time_at": "2026-06-01T08:00:00.000+00:00"},)


def counted_events(*rows):
    """Cue events of animal a at one time: (kind, n_cues, lat, lon, fence_name) each."""
    columns = ["kind", "n_cues", "lat", "lon", "fence_name"]
    frame = pd.DataFrame(rows, columns=columns).assign(animal="a", time=at(0), source="e.csv")
    return frame.astype({"lat": float, "lon": float})


def test_a_repeated_count_is_kept_once_with_its_real_position():
    events = counted_events(
        ("sound", 2, 0.0, 0.0, "A"), ("sound", 2, 50.0, 10.0, "A"), ("sound", 2, 50.0, 10.0, "B")
    )
    cleaned, findings = clean_cue_events(events)
    assert cleaned[["n_cues", "lat"]].values.tolist() == [[2, 50.0]]
    assert counts(findings) == {
        "duplicate_events": 2,
        "conflicting_events": 0,
        "invalid_event_positions": 0,
    }


def test_repeats_with_other_counts_are_conflicts_and_kinds_stay_apart():
    events = counted_events(
        ("sound", 2, 50.0, 10.0, "A"), ("sound", 3, 50.0, 10.0, "A"), ("pulse", 1, 50.0, 10.0, "A")
    )
    cleaned, findings = clean_cue_events(events)
    assert sorted(cleaned["kind"]) == ["pulse", "sound"]
    assert counts(findings)["conflicting_events"] == 1
    assert findings[1].examples[0]["kind"] == "sound"


def test_high_cue_counts_are_reported_highest_first():
    events = counted_events(
        ("sound", MAX_CUES_PER_ROW + 1, 50.0, 10.0, "A"), ("pulse", 201, 50.0, 10.0, "A")
    )
    (finding,) = find_high_cue_counts(events)
    assert finding.count == 2
    assert [example["cues"] for example in finding.examples] == [201, MAX_CUES_PER_ROW + 1]
    assert not finding.is_removal


def test_cue_kinds_in_report_examples_are_translated():
    values = ValueFormatter(TextCatalog.load("de"), "Europe/Berlin").format({"kind": "pulse"})
    assert values == {"kind": "Stromimpuls"}


def test_conflicts_are_counted_against_the_kept_copy():
    events = counted_events(
        ("sound", 1, 50.0, 10.0, "A"), ("sound", 2, 50.0, 10.0, "A"), ("sound", 2, 50.0, 10.0, "A")
    )
    cleaned, findings = clean_cue_events(events)
    assert cleaned["n_cues"].tolist() == [1]
    assert counts(findings)["conflicting_events"] == 2
