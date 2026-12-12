# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_import_wizard                                  ║
# ║  « files in, site out »                                          ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Recognising files, the import job and                           ║
# ║  the wizard pages, offscreen.                                    ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Import wizard: recognising files, the import job and the pages, offscreen."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtWidgets import QWizard

from conftest import VENDOR_FIXTURES, vendor_files
from fencelens.errors import ImportFormatError
from fencelens.gui import import_wizard
from fencelens.gui.import_wizard import ImportWizard, WizardJob, import_site, recognise_files
from fencelens.i18n import TextCatalog
from fencelens.importers.pipeline import ImportRequest
from fencelens.model.project import ProjectFile
from fencelens.model.site import SiteInfo
from qt_helpers import wait_for_jobs

TEXTS = TextCatalog.load("en")


def job(project: Path, paths: list[Path], site: str = "Hilltop") -> WizardJob:
    return WizardJob(project, ImportRequest(paths, SiteInfo(site, "Europe/Berlin")), TEXTS)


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


def test_import_site_stores_and_derives(tmp_path):
    project = tmp_path / "new.fencelens"
    stages = []
    outcome = import_site(job(project, vendor_files("monil")), lambda s, _f: stages.append(s))
    assert "derive" in stages and any("Hilltop" in line for line in outcome.lines)
    assert outcome.site == "Hilltop" and outcome.is_derived
    with ProjectFile.open(project) as opened:
        assert opened.site_names() == ["Hilltop"]
        assert not opened.load_derived("Hilltop", "fence_periods").empty


def test_a_failed_import_removes_a_new_project_but_keeps_an_old_one(tmp_path, project_path):
    notes = tmp_path / "notes.csv"
    notes.write_text("a,b\n1,2\n", encoding="utf-8")
    new = tmp_path / "new.fencelens"
    with pytest.raises(ImportFormatError):
        import_site(job(new, [notes]), lambda *_: None)
    assert not new.exists()
    with pytest.raises(ImportFormatError):
        import_site(job(project_path, [notes]), lambda *_: None)
    assert project_path.exists()


def test_a_failed_derive_keeps_the_stored_site(tmp_path, monkeypatch):
    def fail(_inputs):
        raise ValueError("site Hilltop has no positions")

    monkeypatch.setattr(import_wizard, "run_derive", fail)
    project = tmp_path / "new.fencelens"
    outcome = import_site(job(project, vendor_files("monil")), lambda *_: None)
    assert not outcome.is_derived and "Hilltop is stored" in outcome.lines[-1]
    assert "no positions" in outcome.lines[-1]
    with ProjectFile.open(project) as opened:
        assert opened.site_names() == ["Hilltop"]


@pytest.fixture
def wizard(qapp, project_path):
    dialog = ImportWizard(TEXTS, project_path, None)
    yield dialog
    dialog.deleteLater()


def test_pages_say_what_is_missing(wizard, tmp_path, project_path):
    page = wizard.project_page
    assert page.isComplete() and not page.problem.text()
    page.edit.setText(str(tmp_path / "missing_folder" / "x"))
    assert not page.isComplete() and "missing_folder" in page.problem.text()
    page.edit.setText("")
    assert not page.isComplete() and "Browse" in page.problem.text()
    page.edit.setText(str(project_path.with_suffix("")))
    assert wizard.project_path == project_path
    page.edit.setText(str(tmp_path / "study.v2"))
    assert wizard.project_path.name == "study.v2.fencelens"
    page.edit.setText(str(project_path))
    wizard.site_page.name.setText("Demo")
    assert "already has a site called Demo" in wizard.site_page.problem.text()
    assert not wizard.site_page.isComplete()
    wizard.site_page.name.setText("Hilltop")
    assert wizard.site_page.isComplete()
    assert not wizard.files_page.isComplete()


def test_files_page_lists_files_and_recognises_them(wizard):
    page = wizard.files_page
    page.paths = vendor_files("monil")
    page._recognise()
    assert page.isComplete() and page.list.count() == len(page.paths)
    page._clear()
    assert not page.isComplete() and page.list.count() == 0


def test_run_page_imports_and_reports(wizard):
    wizard.site_page.name.setText("Hilltop")
    wizard.files_page.paths = vendor_files("monil")
    wizard.files_page._recognise()
    assert wizard.files_page.isCommitPage()
    run = wizard.run_page
    run.initializePage()
    cancel = wizard.button(QWizard.WizardButton.CancelButton)
    assert run.is_running and not cancel.isEnabled()
    wizard.reject()
    assert wizard.result() == 0 and run.is_running
    wait_for_jobs()
    assert run.isComplete() and wizard.result_site == "Hilltop" and cancel.isEnabled()
    assert "Hilltop" in run.report.toPlainText()
    with ProjectFile.open(wizard.project_path) as opened:
        assert opened.site_names() == ["Demo", "Hilltop"]


def test_every_page_and_button_has_a_tip_and_a_help_link(wizard):
    pages = [wizard.page(n) for n in wizard.pageIds()]
    buttons = [wizard.project_page.findChild(type(wizard.button(wizard.WizardButton.NextButton)))]
    for control in [*pages, *buttons, wizard.site_page.name, wizard.site_page.zone]:
        assert control.toolTip(), control
        assert 'href="help://' in control.whatsThis(), control
