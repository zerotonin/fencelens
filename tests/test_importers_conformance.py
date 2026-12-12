# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_importers_conformance                          ║
# ║  « every vendor, same checks »                                   ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Detection, bundle shape, project round trip.                    ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Checks every importer must pass; a new vendor gets them for free.

Each registered importer needs a fixture folder ``tests/fixtures/vendors/<name>/``.
The generic CSV importer is checked with the preset in its fixture folder, and
the made-up vendor of the developer guide (``tests/acme.py``) like a registered one.
"""

from __future__ import annotations

import pytest

from acme import AcmeImporter
from conftest import VENDOR_FIXTURES, vendor_files
from fencelens.constants import MIN_DETECT_CONFIDENCE
from fencelens.errors import ImportFormatError
from fencelens.importers import IMPORTERS, detect_importer
from fencelens.importers.mapping import load_mapping
from fencelens.importers.pipeline import ImportRequest, run_import
from fencelens.importers.vendors.generic_csv import GenericCsvImporter
from fencelens.model.bundle import BUNDLE_COLUMNS, REQUIRED_TABLES, validate_bundle
from fencelens.model.project import ProjectFile
from fencelens.model.site import SiteInfo

NAMES = [importer.name for importer in IMPORTERS]
GENERIC = GenericCsvImporter(load_mapping(VENDOR_FIXTURES / "generic_csv" / "mapping.json"))
ALL = [*IMPORTERS, GENERIC, AcmeImporter()]
ALL_NAMES = [importer.name for importer in ALL]
UNRECOGNISED = 0.1


@pytest.mark.parametrize("importer", ALL, ids=ALL_NAMES)
def test_detects_its_own_fixture_and_no_other(importer):
    assert importer.detect(vendor_files(importer.name)) >= MIN_DETECT_CONFIDENCE
    for other in ALL_NAMES:
        if other != importer.name:
            assert importer.detect(vendor_files(other)) <= UNRECOGNISED, other


@pytest.mark.parametrize("importer", ALL, ids=ALL_NAMES)
def test_ignores_unrelated_unreadable_and_empty_files(importer, tmp_path):
    unrelated = tmp_path / "notes.csv"
    unrelated.write_text("date,comment\n2026-06-01,rain\n", encoding="utf-8")
    binary = tmp_path / "photo.jpg"
    binary.write_bytes(b"\xff\xd8\xff\xe0\x00\x81")
    empty = tmp_path / "empty.csv"
    empty.write_bytes(b"")
    assert importer.detect([unrelated, binary, empty]) <= UNRECOGNISED


@pytest.mark.parametrize("importer", ALL, ids=ALL_NAMES)
def test_reads_a_valid_bundle_from_every_fixture_file(importer):
    bundle = importer.read(vendor_files(importer.name))
    validate_bundle(bundle)
    for table in REQUIRED_TABLES:
        assert not bundle.table(table).empty, table
    assert {source.name for source in bundle.source_files} == {
        path.name for path in vendor_files(importer.name)
    }


@pytest.mark.parametrize("importer", ALL, ids=ALL_NAMES)
def test_refuses_an_unrelated_file_with_its_name(importer, tmp_path):
    unrelated = tmp_path / "notes.csv"
    unrelated.write_text("date,comment\n2026-06-01,rain\n", encoding="utf-8")
    with pytest.raises(ImportFormatError, match="notes.csv"):
        importer.read([*vendor_files(importer.name), unrelated])


@pytest.mark.parametrize("importer", ALL, ids=ALL_NAMES)
def test_imports_every_table_into_a_project_file(importer, tmp_path):
    request = ImportRequest(
        vendor_files(importer.name), SiteInfo("Site", "Europe/Berlin"), importer
    )
    result = run_import(request)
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


@pytest.mark.parametrize("start", ["<!DOCTYPE html><html>", "﻿\n  <html lang='en'>"])
def test_detect_importer_says_when_a_file_is_a_web_page(tmp_path, start):
    page = tmp_path / "gnss.csv"
    page.write_text(start + "<body>Login</body></html>", encoding="utf-8")
    with pytest.raises(ImportFormatError, match="gnss.csv: this is a web page .* Download"):
        detect_importer([page])
