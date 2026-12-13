# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — gui.import_wizard                                   ║
# ║  « four pages from files to dashboard »                          ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Project, site, files and run: import, derive                    ║
# ║  and show both reports.                                          ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Import one site's export files into a project, then derive its measures.

Four pages: the project file, the site (name and time zone), the files
(the format is recognised from them, or a column mapping is chosen for
CSV files of any other layout) and the run with its report. Every page
says what is missing before Next is enabled. Starting the run is final:
there is no way back to run it twice, and Cancel waits until it ends.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import available_timezones

from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
    QWizard,
    QWizardPage,
)

from fencelens.constants import DEFAULT_TIME_ZONE, PROJECT_SUFFIX, ProgressCallback
from fencelens.errors import FencelensError
from fencelens.gui.texts import apply_tips
from fencelens.gui.worker import Handlers, start_task
from fencelens.i18n import TextCatalog
from fencelens.importers import build_mapped_importer, detect_importer
from fencelens.importers.pipeline import ImportRequest, ImportResult, run_import
from fencelens.measures.pipeline import run_derive
from fencelens.model.project import ProjectFile
from fencelens.model.report import render_report
from fencelens.model.site import SiteInfo

PERCENT = 100


@dataclass(frozen=True)
class WizardJob:
    """Everything the run page needs."""

    project: Path
    request: ImportRequest
    texts: TextCatalog


@dataclass(frozen=True)
class WizardOutcome:
    """A stored site, whether its measures were derived, and the report lines."""

    site: str
    is_derived: bool
    lines: list[str]


def import_site(job: WizardJob, progress: ProgressCallback) -> WizardOutcome:
    """Import and store one site, then derive its measures.

    If the import or storing fails, nothing is added (a new project file is
    removed again) and the error propagates. If only deriving fails, the
    site stays stored and the outcome says so; the dashboard offers to
    derive it again.
    """
    result = store_import(job, progress)
    site = result.site.name
    lines = render_report(result.report, job.texts, result.site)
    progress("derive", 0.0)
    try:
        with ProjectFile.open(job.project) as project:
            derived = run_derive(project.load_site_inputs(site))
            project.store_derived(site, derived)
    except (FencelensError, ValueError) as error:
        failed = job.texts.text("wizard.derive_failed", site=site, reason=error)
        return WizardOutcome(site, False, [*lines, "", failed])
    derived_lines = render_report(derived.report, job.texts, result.site)
    return WizardOutcome(site, True, [*lines, "", *derived_lines])


def store_import(job: WizardJob, progress: ProgressCallback) -> ImportResult:
    """Run the import and add the site, all or nothing."""
    is_new = not job.project.exists()
    try:
        result = run_import(job.request, progress)
        with ProjectFile.open(job.project) as project:
            project.add_site(result, progress)
    except BaseException:
        if is_new:
            job.project.unlink(missing_ok=True)
        raise
    return result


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
        for button, key in WIZARD_BUTTONS.items():
            self.setButtonText(button, texts.text(f"wizard.button.{key}.label"))
            apply_tips(self.button(button), texts, f"wizard.button.{key}")
        self.project_page = ProjectPage(texts, project)
        self.site_page = SitePage(texts)
        self.files_page = FilesPage(texts)
        self.run_page = RunPage(self)
        for page in (self.project_page, self.site_page, self.files_page, self.run_page):
            self.addPage(page)

    @property
    def project_path(self) -> Path:
        return self.project_page.path

    def reject(self) -> None:
        """Cancel, Esc and closing do nothing while the import writes to the project."""
        if not self.run_page.is_running:
            super().reject()

    def build_job(self) -> WizardJob:
        site = SiteInfo(self.site_page.name.text().strip(), self.site_page.zone.currentText())
        request = ImportRequest(self.files_page.paths, site, self.files_page.importer)
        return WizardJob(self.project_path, request, self.texts)


def describe_page(page: QWizardPage, texts: TextCatalog, key: str) -> None:
    page.setTitle(texts.text(f"wizard.{key}.label"))
    page.setSubTitle(texts.text(f"wizard.{key}.tip"))
    apply_tips(page, texts, f"wizard.{key}")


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
    """Name the site and give its time zone."""

    def __init__(self, texts: TextCatalog) -> None:
        super().__init__()
        self.texts = texts
        describe_page(self, texts, "site")
        self.name = QLineEdit()
        self.name.textChanged.connect(self._check)
        apply_tips(self.name, texts, "wizard.site_name")
        self.zone = QComboBox()
        self.zone.addItems(sorted(available_timezones()))
        self.zone.setCurrentText(DEFAULT_TIME_ZONE)
        apply_tips(self.zone, texts, "wizard.time_zone")
        self.problem = QLabel()
        form = QFormLayout(self)
        form.addRow(texts.text("wizard.site_name.label"), self.name)
        form.addRow(texts.text("wizard.time_zone.label"), self.zone)
        form.addRow(self.problem)

    def initializePage(self) -> None:  # noqa: N802
        self._check()

    def isComplete(self) -> bool:  # noqa: N802
        return bool(self.name.text().strip()) and not self.problem.text()

    def _check(self) -> None:
        name, project = self.name.text().strip(), self.wizard().project_path
        is_taken = project.is_file() and name in read_site_names(project)
        self.problem.setText(self.texts.text("wizard.site_taken", site=name) if is_taken else "")
        self.completeChanged.emit()


def read_site_names(project: Path) -> list[str]:
    try:
        with ProjectFile.open(project) as opened:
            return opened.site_names()
    except FencelensError:
        return []


class FilesPage(QWizardPage):
    """Pick the export files; shows which format was recognised, or why none."""

    def __init__(self, texts: TextCatalog) -> None:
        super().__init__()
        self.texts = texts
        self.paths: list[Path] = []
        self.mapping: Path | None = None
        self.importer = None
        describe_page(self, texts, "files")
        # Starting the import is final: the run page has no Back, so it never runs twice.
        self.setCommitPage(True)
        self.list = QListWidget()
        apply_tips(self.list, texts, "wizard.files")
        self.status = QLabel()
        self.status.setWordWrap(True)
        buttons = QHBoxLayout()
        for key, slot in (("add_files", self._add), ("clear_files", self._clear)):
            buttons.addWidget(self._button(key, slot))
        buttons.addWidget(self._button("mapping", self._choose_mapping))
        column = QVBoxLayout(self)
        column.addWidget(self.list)
        column.addLayout(buttons)
        column.addWidget(self.status)

    def isComplete(self) -> bool:  # noqa: N802
        return bool(self.paths) and self.status.property("ok") is True

    def _button(self, key: str, slot: Callable[[], None]) -> QPushButton:
        button = QPushButton(self.texts.text(f"wizard.{key}.label"))
        apply_tips(button, self.texts, f"wizard.{key}")
        button.clicked.connect(slot)
        return button

    def _add(self) -> None:
        names, _ = QFileDialog.getOpenFileNames(self, self.texts.text("wizard.add_files.label"))
        self.paths += [Path(name) for name in names if Path(name) not in self.paths]
        self._recognise()

    def _clear(self) -> None:
        self.paths, self.mapping = [], None
        self._recognise()

    def _choose_mapping(self) -> None:
        name, _ = QFileDialog.getOpenFileName(
            self, self.texts.text("wizard.mapping.label"), "", "*.json"
        )
        if name:
            self.mapping = Path(name)
            self._recognise()

    def _recognise(self) -> None:
        self.list.clear()
        self.list.addItems([path.name for path in self.paths])
        is_ok, message = recognise_files(self.paths, self.mapping, self.texts)
        self.importer = self._importer if is_ok else None
        self.status.setText(message)
        self.status.setProperty("ok", is_ok)
        self.completeChanged.emit()

    @property
    def _importer(self) -> object:
        return build_mapped_importer(self.mapping) if self.mapping else None


def recognise_files(
    paths: list[Path], mapping: Path | None, texts: TextCatalog
) -> tuple[bool, str]:
    """Whether the files can be imported, and a sentence saying how or why not."""
    if not paths:
        return False, texts.text("wizard.no_files")
    try:
        if mapping is not None:
            build_mapped_importer(mapping)
            return True, texts.text("wizard.uses_mapping", mapping=mapping.name)
        importer = detect_importer(paths)
    except FencelensError as error:
        return False, texts.text("wizard.not_recognised", reason=str(error))
    return True, texts.text("wizard.recognised", importer=importer.name)


class RunPage(QWizardPage):
    """Runs the import and shows its report; Finish opens the site."""

    def __init__(self, wizard: ImportWizard) -> None:
        super().__init__()
        self.texts = wizard.texts
        self.is_done = False
        self.is_running = False
        describe_page(self, wizard.texts, "run")
        self.bar = QProgressBar()
        self.stage = QLabel()
        self.report = QPlainTextEdit(readOnly=True)
        self.report.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        column = QVBoxLayout(self)
        for widget in (self.stage, self.bar, self.report):
            column.addWidget(widget)

    def initializePage(self) -> None:  # noqa: N802
        """Start the run; Cancel waits until it ends (the page is reached once)."""
        self.is_done, self.is_running = False, True
        self.report.clear()
        self.wizard().button(QWizard.WizardButton.CancelButton).setEnabled(False)
        job = self.wizard().build_job()
        handlers = Handlers(self._on_done, self._on_failed, self._on_progress)
        start_task(lambda progress: import_site(job, progress), handlers, self)

    def isComplete(self) -> bool:  # noqa: N802
        return self.is_done

    def _on_progress(self, stage: str, fraction: float) -> None:
        self.stage.setText(self.texts.text(f"status.{stage}"))
        # Deriving reports no fraction: show a busy bar instead of one stuck at 0 %.
        self.bar.setRange(0, 0 if stage == "derive" else PERCENT)
        self.bar.setValue(round(fraction * PERCENT))

    def _on_done(self, outcome: WizardOutcome) -> None:
        self.wizard().result_site = outcome.site
        stage = "wizard.done" if outcome.is_derived else "wizard.done_not_derived"
        self._finish(self.texts.text(stage), "\n".join(outcome.lines))

    def _on_failed(self, message: str) -> None:
        self._finish(self.texts.text("wizard.failed"), message)

    def _finish(self, stage: str, text: str) -> None:
        self.stage.setText(stage)
        self.bar.setRange(0, PERCENT)
        self.bar.setValue(PERCENT)
        self.report.setPlainText(text)
        self.is_done, self.is_running = True, False
        self.wizard().button(QWizard.WizardButton.CancelButton).setEnabled(True)
        self.completeChanged.emit()
