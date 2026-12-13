# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_wizard_files                                   ║
# ║  « each file once, the right reader »                            ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  File lists and the collar-files page.                           ║
# ╚══════════════════════════════════════════════════════════════════╝
"""File lists in the wizard and the collar-files page: recognised formats, mappings."""

from __future__ import annotations

from conftest import VENDOR_FIXTURES, vendor_files
from fencelens.gui.wizard_files import FileList, FilesPage, recognise_files
from fencelens.i18n import TextCatalog

TEXTS = TextCatalog.load("en")


def test_recognise_files_names_the_vendor_or_the_reason(tmp_path):
    assert recognise_files([], None, TEXTS) == (False, "Add the export files of one site.")
    is_ok, message = recognise_files(vendor_files("monil"), None, TEXTS)
    assert is_ok and "monil" in message.lower()
    notes = tmp_path / "notes.csv"
    notes.write_text("a,b\n1,2\n", encoding="utf-8")
    is_ok, message = recognise_files([notes], None, TEXTS)
    assert not is_ok and "notes.csv" in message and "column mapping" in message


def test_a_column_mapping_is_checked_before_it_is_used(tmp_path):
    folder = VENDOR_FIXTURES / "generic_csv"
    is_ok, message = recognise_files(vendor_files("generic_csv"), folder / "mapping.json", TEXTS)
    assert is_ok and "mapping.json" in message
    bad = tmp_path / "bad.json"
    bad.write_text("[]", encoding="utf-8")
    is_ok, message = recognise_files(vendor_files("generic_csv"), bad, TEXTS)
    assert not is_ok and "bad.json" in message


def test_a_file_list_shows_each_file_once(qapp, tmp_path):
    files = FileList(TEXTS, "wizard.files")
    paths = [tmp_path / "a.csv", tmp_path / "b.csv"]
    files.set_paths([*paths, paths[0]])
    assert files.paths == paths and files.list.count() == 2
    files.clear()
    assert files.paths == [] and files.list.count() == 0


def test_files_page_recognises_the_files_and_clear_forgets_the_mapping(qapp):
    page = FilesPage(TEXTS)
    page.mapping = VENDOR_FIXTURES / "generic_csv" / "mapping.json"
    page.files.set_paths(vendor_files("generic_csv"))
    assert page.isComplete() and page.importer is not None
    page.files.clear()
    assert not page.isComplete() and page.mapping is None and page.importer is None
    page.files.set_paths(vendor_files("monil"))
    assert page.isComplete() and page.files.list.count() == len(page.paths)
