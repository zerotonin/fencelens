# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — gui.import_wizard                                   ║
# ║  « from files to dashboard »                                     ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Project, site, collar files, weather, space                     ║
# ║  weather and run; a site already in the                          ║
# ║  project skips the collar files.                                 ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Import one site's collar files with weather and space weather, then derive.

Pages: the project file; the site (a new one, or one already in the
project); the collar export files (new sites only); weather; space
weather; and the run with its report. Every page says what is missing
before Next is enabled. Starting the run is final: the run page has no
Back, so nothing runs twice, and Cancel does nothing while it runs.
"""

from __future__ import annotations

from pathlib import Path
from zoneinfo import available_timezones

from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
    QWidget,
    QWizard,
    QWizardPage,
)

from fencelens.constants import DEFAULT_TIME_ZONE, PROJECT_SUFFIX
from fencelens.errors import FencelensError
from fencelens.gui.texts import apply_tips
from fencelens.gui.wizard_files import FilesPage, describe_page
from fencelens.gui.wizard_job import WizardJob, WizardOutcome, run_wizard_job
from fencelens.gui.wizard_series import SpaceWeatherPage, WeatherPage
from fencelens.gui.worker import Handlers, start_task
from fencelens.i18n import TextCatalog
from fencelens.importers.pipeline import ImportRequest
from fencelens.model.project import ProjectFile
from fencelens.model.site import SiteInfo

PERCENT = 100
# Stages that report no fraction: a busy bar instead of one stuck at 0 %.
BUSY_STAGES = frozenset({"weather", "space_weather", "derive"})

WIZARD_BUTTONS = {
    QWizard.WizardButton.BackButton: "back",
    QWizard.WizardButton.NextButton: "next",
    QWizard.WizardButton.CommitButton: "commit",
    QWizard.WizardButton.FinishButton: "finish",
    QWizard.WizardButton.CancelButton: "cancel",
}


class ImportWizard(QWizard):
    """Guides one import; ``result_site`` is set once the site is stored."""

    def __init__(self, texts: TextCatalog, project: Path | None, parent: QWidget) -> None:
        super().__init__(parent)
        self.texts = texts
        self.result_site = ""
        self.setWindowTitle(texts.text("wizard.title"))
        self._set_up_buttons()
        self.project_page = ProjectPage(texts, project)
        self.site_page = SitePage(texts)
        self.files_page = FilesPage(texts)
        self.weather_page = WeatherPage(texts)
        self.space_weather_page = SpaceWeatherPage(texts)
        self.run_page = RunPage(self)
        for page in (self.project_page, self.site_page, self.files_page):
            self.addPage(page)
        self.weather_id = self.addPage(self.weather_page)
        self.addPage(self.space_weather_page)
        self.addPage(self.run_page)

    def _set_up_buttons(self) -> None:
        """Label and explain the buttons, the plain Back button Qt keeps for Aero included."""
        back = QWizard.WizardButton.BackButton
        # In the Aero style (Windows) button(Back) is Qt's arrow in the title bar; where
        # Aero is off, Qt shows a plain Back button instead, which must explain itself too.
        plain_back = QPushButton(self.texts.text(f"wizard.button.{WIZARD_BUTTONS[back]}.label"))
        apply_tips(plain_back, self.texts, f"wizard.button.{WIZARD_BUTTONS[back]}")
        self.setButton(back, plain_back)
        for button, key in WIZARD_BUTTONS.items():
            self.setButtonText(button, self.texts.text(f"wizard.button.{key}.label"))
            apply_tips(self.button(button), self.texts, f"wizard.button.{key}")

    @property
    def project_path(self) -> Path:
        return self.project_page.path

    @property
    def site_name(self) -> str:
        return self.site_page.site_name

    def reject(self) -> None:
        """Cancel, Esc and closing do nothing while the run writes to the project."""
        if not self.run_page.is_running:
            super().reject()

    def build_job(self) -> WizardJob:
        request = None
        if self.site_page.is_new_site:
            site = SiteInfo(self.site_name, self.site_page.zone.currentText())
            request = ImportRequest(self.files_page.paths, site, self.files_page.importer)
        weather = self.weather_page.choice_made()
        space_weather = self.space_weather_page.choice_made()
        return WizardJob(
            self.project_path, self.site_name, self.texts, request, weather, space_weather
        )


class ProjectPage(QWizardPage):
    """Choose an existing project file or name a new one."""

    def __init__(self, texts: TextCatalog, project: Path | None) -> None:
        super().__init__()
        self.texts = texts
        describe_page(self, texts, "project")
        self.edit = QLineEdit(str(project) if project else "")
        self.edit.textChanged.connect(self._check)
        apply_tips(self.edit, texts, "wizard.project")
        browse = QPushButton(texts.text("wizard.browse.label"))
        apply_tips(browse, texts, "wizard.browse")
        browse.clicked.connect(self._browse)
        self.problem = QLabel()
        self.problem.setWordWrap(True)
        row = QHBoxLayout()
        row.addWidget(self.edit)
        row.addWidget(browse)
        column = QVBoxLayout(self)
        column.addLayout(row)
        column.addWidget(self.problem)
        self._check()

    @property
    def path(self) -> Path:
        """The typed name; ``.fencelens`` is added unless it is there (``study.v2.fencelens``)."""
        path = Path(self.edit.text().strip())
        return path if path.suffix == PROJECT_SUFFIX else path.with_name(path.name + PROJECT_SUFFIX)

    def isComplete(self) -> bool:  # noqa: N802
        return not self.problem.text()

    def _check(self) -> None:
        if not self.edit.text().strip():
            problem = self.texts.text("wizard.project_missing")
        elif not self.path.parent.is_dir():
            problem = self.texts.text("wizard.folder_missing", folder=self.path.parent)
        else:
            problem = ""
        self.problem.setText(problem)
        self.completeChanged.emit()

    def _browse(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self,
            self.texts.text("wizard.project.label"),
            self.edit.text(),
            f"*{PROJECT_SUFFIX}",
            options=QFileDialog.Option.DontConfirmOverwrite,
        )
        if path:
            self.edit.setText(path)


class SitePage(QWizardPage):
    """A new site (name and time zone), or a site already in the project."""

    def __init__(self, texts: TextCatalog) -> None:
        super().__init__()
        self.texts = texts
        describe_page(self, texts, "site")
        self.new_site = QRadioButton(texts.text("wizard.new_site.label"), checked=True)
        self.existing_site = QRadioButton(texts.text("wizard.existing_site.label"))
        self.name = QLineEdit()
        self.zone = QComboBox()
        self.zone.addItems(sorted(available_timezones()))
        self.zone.setCurrentText(DEFAULT_TIME_ZONE)
        self.existing = QComboBox()
        for widget, key in (
            (self.new_site, "wizard.new_site"),
            (self.existing_site, "wizard.existing_site"),
            (self.name, "wizard.site_name"),
            (self.zone, "wizard.time_zone"),
            (self.existing, "wizard.site_list"),
        ):
            apply_tips(widget, texts, key)
        self.name.textChanged.connect(self._check)
        self.new_site.toggled.connect(self._check)
        self.problem = QLabel()
        self._site_names: list[str] = []
        self._lay_out()

    @property
    def is_new_site(self) -> bool:
        return self.new_site.isChecked()

    @property
    def site_name(self) -> str:
        return self.name.text().strip() if self.is_new_site else self.existing.currentText()

    def initializePage(self) -> None:  # noqa: N802
        project = self.wizard().project_path
        names = read_site_names(project) if project.is_file() else []
        self._site_names = names
        self.existing.clear()
        self.existing.addItems(names)
        self.existing_site.setEnabled(bool(names))
        if not names:
            self.new_site.setChecked(True)
        self._check()

    def isComplete(self) -> bool:  # noqa: N802
        return bool(self.site_name) and not self.problem.text()

    def nextId(self) -> int:  # noqa: N802
        """A site already in the project needs no collar files: straight on to weather."""
        return super().nextId() if self.is_new_site else self.wizard().weather_id

    def _lay_out(self) -> None:
        form = QFormLayout(self)
        form.addRow(self.new_site)
        form.addRow(self.texts.text("wizard.site_name.label"), self.name)
        form.addRow(self.texts.text("wizard.time_zone.label"), self.zone)
        form.addRow(self.existing_site)
        form.addRow(self.texts.text("wizard.site_list.label"), self.existing)
        form.addRow(self.problem)

    def _check(self) -> None:
        is_new = self.is_new_site
        self.name.setEnabled(is_new)
        self.zone.setEnabled(is_new)
        self.existing.setEnabled(not is_new)
        # The names are read once per visit, not on every keystroke.
        name = self.name.text().strip()
        is_taken = is_new and name in self._site_names
        self.problem.setText(self.texts.text("wizard.site_taken", site=name) if is_taken else "")
        self.completeChanged.emit()


def read_site_names(project: Path) -> list[str]:
    try:
        with ProjectFile.open(project) as opened:
            return opened.site_names()
    except FencelensError:
        return []


class RunPage(QWizardPage):
    """Runs the import and shows its report; Finish opens the site."""

    def __init__(self, wizard: ImportWizard) -> None:
        super().__init__()
        self.texts = wizard.texts
        self.is_done = False
        self.is_running = False
        self._failed_key = "wizard.failed"
        describe_page(self, wizard.texts, "run")
        self.bar = QProgressBar()
        self.stage = QLabel()
        self.report = QPlainTextEdit(readOnly=True)
        self.report.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        column = QVBoxLayout(self)
        for widget in (self.stage, self.bar, self.report):
            column.addWidget(widget)

    def initializePage(self) -> None:  # noqa: N802
        """Start the run; Cancel does nothing until it ends (the page is reached once)."""
        self.is_done, self.is_running = False, True
        self.report.clear()
        self.wizard().button(QWizard.WizardButton.CancelButton).setEnabled(False)
        job = self.wizard().build_job()
        self._failed_key = "wizard.failed" if job.request else "wizard.failed_existing"
        handlers = Handlers(self._on_done, self._on_failed, self._on_progress)
        start_task(lambda progress: run_wizard_job(job, progress), handlers, self)

    def isComplete(self) -> bool:  # noqa: N802
        return self.is_done

    def _on_progress(self, stage: str, fraction: float) -> None:
        self.stage.setText(self.texts.text(f"status.{stage}"))
        self.bar.setRange(0, 0 if stage in BUSY_STAGES else PERCENT)
        self.bar.setValue(round(fraction * PERCENT))

    def _on_done(self, outcome: WizardOutcome) -> None:
        self.wizard().result_site = outcome.site
        stage = "wizard.done" if outcome.is_derived else "wizard.done_not_derived"
        self._finish(self.texts.text(stage), "\n".join(outcome.lines))

    def _on_failed(self, message: str) -> None:
        self._finish(self.texts.text(self._failed_key), message)

    def _finish(self, stage: str, text: str) -> None:
        self.stage.setText(stage)
        self.bar.setRange(0, PERCENT)
        self.bar.setValue(PERCENT)
        self.report.setPlainText(text)
        self.is_done, self.is_running = True, False
        self.wizard().button(QWizard.WizardButton.CancelButton).setEnabled(True)
        self.completeChanged.emit()
