# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_bundle                                         ║
# ║  « importer bugs stop here »                                     ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Source-file identity and the bundle check.                      ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Source-file identity and the bundle check every importer must pass."""

from __future__ import annotations

import hashlib

import pandas as pd
import pytest

from bundles import build_bundle, square
from fencelens.model.bundle import SourceFile, validate_bundle, validate_rings


def test_source_file_hashes_the_content_and_keeps_only_the_name(tmp_path):
    path = tmp_path / "export.csv"
    path.write_bytes(b"a,b\n1,2\n")
    source = SourceFile.from_path(path)
    assert source == SourceFile("export.csv", hashlib.sha256(b"a,b\n1,2\n").hexdigest(), 8)


@pytest.fixture
def bundle():
    return build_bundle()


def test_a_valid_bundle_passes(bundle):
    validate_bundle(bundle)


def test_missing_column_is_named(bundle):
    with pytest.raises(ValueError, match="'fixes' lacks columns \\['lat'\\]"):
        validate_bundle(bundle.replace(fixes=bundle.fixes.drop(columns="lat")))


def test_local_times_are_refused(bundle):
    local = bundle.fixes.assign(time=bundle.fixes["time"].dt.tz_convert("Europe/Berlin"))
    with pytest.raises(ValueError, match="not in UTC"):
        validate_bundle(bundle.replace(fixes=local))


def test_naive_times_are_refused(bundle):
    naive = bundle.fixes.assign(time=bundle.fixes["time"].dt.tz_localize(None))
    with pytest.raises(ValueError, match="not in UTC"):
        validate_bundle(bundle.replace(fixes=naive))


def test_coordinates_as_text_are_refused(bundle):
    text = bundle.fixes.assign(lat=bundle.fixes["lat"].astype(str))
    with pytest.raises(ValueError, match="'fixes': 'lat' is not a float column"):
        validate_bundle(bundle.replace(fixes=text))


def test_numeric_ids_are_refused(bundle):
    numeric = bundle.fixes.assign(animal=range(len(bundle.fixes)))
    with pytest.raises(ValueError, match="'animal' is not a text column"):
        validate_bundle(bundle.replace(fixes=numeric))


def test_unknown_vocabulary_is_named(bundle):
    events = bundle.cue_events.assign(kind="epulse")
    with pytest.raises(ValueError, match="unknown kinds \\['epulse'\\]"):
        validate_bundle(bundle.replace(cue_events=events))


@pytest.mark.parametrize(
    ("table", "column", "value", "message"),
    [
        ("fixes", "animal", "zz", "'fixes': unknown animal"),
        ("cue_events", "animal", "zz", "'cue_events': unknown animal"),
        ("fixes", "source", "other.csv", "'fixes': unknown source"),
        ("fence_rings", "fence", "f9", "'fence_rings': unknown fence"),
    ],
)
def test_rows_must_point_to_known_animals_files_and_fences(bundle, table, column, value, message):
    changed = bundle.table(table).assign(**{column: value})
    with pytest.raises(ValueError, match=message):
        validate_bundle(bundle.replace(**{table: changed}))


def test_source_files_with_the_same_name_are_refused(bundle):
    twice = bundle.replace(source_files=(*bundle.source_files, bundle.source_files[0]))
    with pytest.raises(ValueError, match="share a name"):
        validate_bundle(twice)


def ring(coordinates):
    return pd.DataFrame(
        [("f1", "border", 0, coordinates)], columns=["fence", "kind", "ring_no", "coordinates"]
    )


@pytest.mark.parametrize(
    ("coordinates", "message"),
    [
        (square(10.0, 50.0, 0.01)[:-1], "is not closed"),
        (((10.0, 50.0), (10.1, 50.0), (10.0, 50.0)), "has 3 points"),
        (
            ((10.0, 50.0), (10.1, float("nan")), (10.1, 50.1), (10.0, 50.0)),
            "has missing or impossible coordinates",
        ),
        (((10.0, 50.0), (float("inf"), 50.0), (10.1, 50.1), (10.0, 50.0)), "has missing or"),
        (((10.0, 50.0), (190.0, 50.0), (10.1, 50.1), (10.0, 50.0)), "has missing or"),
    ],
)
def test_broken_rings_are_named(coordinates, message):
    with pytest.raises(ValueError, match=f"ring 'border' of fence 'f1' {message}"):
        validate_rings(ring(coordinates))


def test_times_as_text_are_refused_with_a_value_error(bundle):
    text = bundle.fences.assign(version_time=bundle.fences["version_time"].astype(str))
    with pytest.raises(ValueError, match="'version_time' is not in UTC"):
        validate_bundle(bundle.replace(fences=text))


@pytest.mark.parametrize("table", ["animals", "fixes"])
def test_required_tables_must_have_rows(bundle, table):
    with pytest.raises(ValueError, match=f"'{table}' is empty"):
        validate_bundle(bundle.replace(**{table: bundle.table(table).iloc[0:0]}))


@pytest.mark.parametrize("n_cues", [0, 1.5])
def test_cue_counts_must_be_whole_numbers_of_at_least_one(bundle, n_cues):
    with pytest.raises(ValueError, match="'n_cues' must hold whole numbers"):
        validate_bundle(bundle.replace(cue_events=bundle.cue_events.assign(n_cues=n_cues)))


def test_fences_and_events_may_be_empty(bundle):
    empty = bundle.replace(
        cue_events=bundle.cue_events.iloc[0:0],
        fences=bundle.fences.iloc[0:0],
        fence_rings=bundle.fence_rings.iloc[0:0],
    )
    validate_bundle(empty)
