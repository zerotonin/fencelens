# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_importers_conformance                          ║
# ║  « every vendor, same checks »                                   ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Detection, bundle shape, project round trip.                    ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Checks every registered importer must pass; a new vendor gets them for free.

Each importer needs a fixture folder ``tests/fixtures/vendors/<name>/``.
"""

from __future__ import annotations

import pytest

from conftest import vendor_files
from fencelens.constants import MIN_DETECT_CONFIDENCE
from fencelens.errors import ImportFormatError
from fencelens.importers import IMPORTERS, detect_importer
from fencelens.importers.pipeline import run_import
from fencelens.model.bundle import BUNDLE_COLUMNS, validate_bundle
from fencelens.model.project import ProjectFile
from fencelens.model.site import SiteInfo

NAMES = [importer.name for importer in IMPORTERS]
UNRECOGNISED = 0.1


@pytest.mark.parametrize("importer", IMPORTERS, ids=NAMES)
def test_detects_its_own_fixture_and_no_other(importer):
    assert importer.detect(vendor_files(importer.name)) >= MIN_DETECT_CONFIDENCE
    for other in NAMES:
        if other != importer.name:
            assert importer.detect(vendor_files(other)) <= UNRECOGNISED


@pytest.mark.parametrize("importer", IMPORTERS, ids=NAMES)
def test_ignores_unrelated_unreadable_and_empty_files(importer, tmp_path):
    unrelated = tmp_path / "notes.csv"
    unrelated.write_text("date,comment\n2026-06-01,rain\n", encoding="utf-8")
    binary = tmp_path / "photo.jpg"
    binary.write_bytes(b"\xff\xd8\xff\xe0\x00\x81")
    empty = tmp_path / "empty.csv"
    empty.write_bytes(b"")
    assert importer.detect([unrelated, binary, empty]) <= UNRECOGNISED


@pytest.mark.parametrize("importer", IMPORTERS, ids=NAMES)
def test_reads_a_valid_bundle_with_every_table(importer):
    bundle = importer.read(vendor_files(importer.name))
    validate_bundle(bundle)
    for table in BUNDLE_COLUMNS:
        assert not bundle.table(table).empty, table
    assert {source.name for source in bundle.source_files} == {
        path.name for path in vendor_files(importer.name)
    }


@pytest.mark.parametrize("importer", IMPORTERS, ids=NAMES)
def test_imports_every_table_into_a_project_file(importer, tmp_path):
    result = run_import(vendor_files(importer.name), SiteInfo("Site", "Europe/Berlin"))
    with ProjectFile.open(tmp_path / "study.fencelens") as project:
        project.add_site(result)
        for table in BUNDLE_COLUMNS:
            assert len(project.load_table(table)) == len(result.bundle.table(table)), table


@pytest.mark.parametrize("name", NAMES)
def test_detect_importer_picks_the_right_one(name):
    assert detect_importer(vendor_files(name)).name == name


def test_detect_importer_refuses_unknown_files(tmp_path):
    unrelated = tmp_path / "notes.csv"
    unrelated.write_text("a,b\n", encoding="utf-8")
    with pytest.raises(ImportFormatError, match="notes.csv: no importer recognises"):
        detect_importer([unrelated])


def test_detect_importer_names_a_missing_file(tmp_path):
    with pytest.raises(ImportFormatError, match="gone.csv: file does not exist"):
        detect_importer([tmp_path / "gone.csv"])
