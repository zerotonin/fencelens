# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_import_wizard                                  ║
# ║  « files in, site out »                                          ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  The pages in order, a new or an existing                        ║
# ║  site, and the run, offscreen.                                   ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Import wizard: the pages in order, a new or an existing site, the run, offscreen."""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QWizard

from conftest import vendor_files
from fencelens.gui.import_wizard import ImportWizard
from fencelens.i18n import TextCatalog
from fencelens.model.project import ProjectFile
from qt_helpers import wait_for_jobs

TEXTS = TextCatalog.load("en")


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
    wizard.site_page.initializePage()
    wizard.site_page.name.setText("Demo")
    assert "already has a site called Demo" in wizard.site_page.problem.text()
    assert not wizard.site_page.isComplete()
    wizard.site_page.name.setText("Hilltop")
    assert wizard.site_page.isComplete()
    assert not wizard.files_page.isComplete()


def test_a_site_already_in_the_project_skips_the_collar_files(wizard):
    site = wizard.site_page
    site.initializePage()
    assert site.existing_site.isEnabled() and site.existing.currentText() == "Demo"
    assert site.nextId() == wizard.pageIds()[wizard.pageIds().index(site_id(wizard)) + 1]
    site.existing_site.setChecked(True)
    assert site.isComplete() and site.site_name == "Demo" and not site.name.isEnabled()
    assert site.nextId() == wizard.weather_id
    job = wizard.build_job()
    assert job.request is None and job.site == "Demo"


def site_id(wizard: ImportWizard) -> int:
    return next(n for n in wizard.pageIds() if wizard.page(n) is wizard.site_page)


def test_a_new_project_offers_no_existing_site(qapp, tmp_path):
    dialog = ImportWizard(TEXTS, tmp_path / "new.fencelens", None)
    try:
        dialog.site_page.initializePage()
        assert not dialog.site_page.existing_site.isEnabled()
        assert dialog.site_page.new_site.isChecked()
    finally:
        dialog.deleteLater()


def test_starting_the_run_is_final_on_the_space_weather_page(wizard):
    assert wizard.space_weather_page.isCommitPage()
    assert not any(wizard.page(n).isCommitPage() for n in wizard.pageIds()[:-2])


def test_run_page_imports_and_reports(wizard, offline):
    wizard.site_page.name.setText("Hilltop")
    wizard.files_page.files.set_paths(vendor_files("monil"))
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
