# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — gui.wizard_job                                      ║
# ║  « collar files, weather, derive »                               ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  What the import wizard runs, Qt-free;                           ║
# ║  only the collar import is all or nothing.                       ║
# ╚══════════════════════════════════════════════════════════════════╝
"""What the import wizard runs: collar files, weather, space weather, derive.

Qt-free, so the whole run is tested without a window. Only the collar
import is all or nothing. A failed weather or space-weather step is
reported and the run goes on, so the site is kept and the wizard can add
the weather to it later; deriving always comes last.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from fencelens.constants import ProgressCallback
from fencelens.errors import FencelensError, ProjectFileError, SourceExistsError
from fencelens.i18n import TextCatalog
from fencelens.importers.pipeline import ImportRequest, ImportResult, run_import
from fencelens.measures.pipeline import run_derive
from fencelens.model.project import SPACE_WEATHER_SITE, ProjectFile
from fencelens.model.report import render_report
from fencelens.model.series import Period, SeriesImport
from fencelens.model.series_checks import prepare_space_weather, prepare_weather
from fencelens.spaceweather.files import read_space_weather_files
from fencelens.spaceweather.gfz import GfzProvider
from fencelens.spaceweather.gfz_format import INTERVAL_MINUTES
from fencelens.weather import ONLINE_PROVIDERS, ProviderOptions
from fencelens.weather.file_preset import load_weather_preset
from fencelens.weather.files import read_weather_files
from fencelens.weather.online import OnlineChoice, OnlineWeather

NO_SOURCE = "none"
FILES_SOURCE = "file"
GFZ_SOURCE = "gfz"
# What a failed step may raise besides our own errors: unreadable files.
STEP_ERRORS = (FencelensError, OSError)


@dataclass(frozen=True)
class WeatherChoice:
    """The site's new weather: none, a key of ``ONLINE_PROVIDERS``, or files."""

    source: str = NO_SOURCE
    options: ProviderOptions = field(default_factory=dict)
    files: tuple[Path, ...] = ()
    preset: Path | None = None
    is_primary: bool = False


@dataclass(frozen=True)
class SpaceWeatherChoice:
    """New space weather: none, GFZ online, or files."""

    source: str = NO_SOURCE
    files: tuple[Path, ...] = ()


@dataclass(frozen=True)
class WizardJob:
    """Everything the run needs; without ``request`` the site is already in the project."""

    project: Path
    site: str
    texts: TextCatalog
    request: ImportRequest | None = None
    weather: WeatherChoice = field(default_factory=WeatherChoice)
    space_weather: SpaceWeatherChoice = field(default_factory=SpaceWeatherChoice)


@dataclass(frozen=True)
class WizardOutcome:
    """The site, whether its measures were derived, and the report lines."""

    site: str
    is_derived: bool
    lines: list[str]


def run_wizard_job(job: WizardJob, progress: ProgressCallback) -> WizardOutcome:
    """Import the collar files (if any), add weather and space weather, derive.

    Raises:
        FencelensError: If the collar import or storing it fails (then nothing
            is added and a new project file is removed again), or if the
            project file of an existing site is gone.
    """
    if job.request is None and not job.project.is_file():
        raise ProjectFileError(f"{job.project.name} no longer exists; choose the project again")
    lines = import_collar_files(job, progress) if job.request else []
    with ProjectFile.open(job.project) as project:
        is_space_weather_new = False
        try:
            lines += add_weather(project, job, progress)
            space_lines, is_space_weather_new = add_space_weather(project, job, progress)
            lines += space_lines
        except Exception as error:  # noqa: BLE001  the site is stored: report, never pretend
            lines += ["", job.texts.text("wizard.step_stopped", site=job.site, reason=error)]
        progress("derive", 0.0)
        is_derived, derived_lines = derive_site(project, job.site, job.texts)
        if is_space_weather_new:
            derived_lines += derive_other_sites(project, job)
    return WizardOutcome(job.site, is_derived, [*lines, *derived_lines])


def import_collar_files(job: WizardJob, progress: ProgressCallback) -> list[str]:
    result = store_import(job, progress)
    return render_report(result.report, job.texts, result.site)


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


# ─────────────────────────────────────────────────────────────────
#  Weather and space weather: reported, never fatal
# ─────────────────────────────────────────────────────────────────


def add_weather(project: ProjectFile, job: WizardJob, progress: ProgressCallback) -> list[str]:
    """Add the chosen weather to the site; a failure becomes report lines."""
    choice, texts = job.weather, job.texts
    if choice.source == NO_SOURCE:
        return []
    progress("weather", 0.0)
    sent: list[str] = []
    try:
        series = load_weather(project, job, sent)
        project.add_weather(job.site, series, choice.is_primary)
    except SourceExistsError as error:
        exists = texts.text("wizard.weather_exists", site=job.site, label=error.label)
        return ["", exists, *describe_sent(sent, texts)]
    except STEP_ERRORS as error:
        failed = texts.text("wizard.weather_failed", site=job.site, reason=error)
        return ["", failed, *describe_sent(sent, texts)]
    report = render_report(series.report, texts, project.site_info(job.site))
    return ["", *describe_source(series, texts), *describe_sent(sent, texts), *report]


def load_weather(project: ProjectFile, job: WizardJob, sent: list[str]) -> SeriesImport:
    """The weather series; what is sent online goes into ``sent`` before it is sent."""
    choice = job.weather
    if choice.source == FILES_SOURCE:
        bundle = read_weather_files(list(choice.files), load_weather_preset(choice.preset))
        return prepare_weather(bundle, project.site_period(job.site))
    online = OnlineWeather.build(project, job.site, OnlineChoice(choice.source, choice.options))
    # Planning may already contact the service (DWD's station lists); until the plan
    # exists, the registry's description says what may have been sent.
    sent.append(ONLINE_PROVIDERS[choice.source].sends)
    plan = online.plan()
    sent[:] = plan.sent
    return online.fetch(plan)


def add_space_weather(
    project: ProjectFile, job: WizardJob, progress: ProgressCallback
) -> tuple[list[str], bool]:
    """Add the chosen space weather for the site's period; also whether something was added."""
    choice, texts = job.space_weather, job.texts
    period = project.site_period(job.site)
    if covers(project.load_space_weather(), period):
        is_skipped = choice.source == GFZ_SOURCE
        return (["", texts.text("wizard.space_weather_covered")] if is_skipped else []), False
    if choice.source == NO_SOURCE:
        return ["", texts.text("wizard.space_weather_missing", site=job.site)], False
    progress("space_weather", 0.0)
    sent: list[str] = []
    try:
        series = load_space_weather(choice, period, sent)
        project.add_space_weather(series)
    except SourceExistsError as error:
        return ["", texts.text("wizard.space_weather_exists", label=error.label)], False
    except STEP_ERRORS as error:
        failed = texts.text("wizard.space_weather_failed", reason=error)
        return ["", failed, *describe_sent(sent, texts)], False
    report = render_report(series.report, texts, SPACE_WEATHER_SITE)
    return ["", *describe_source(series, texts), *describe_sent(sent, texts), *report], True


def load_space_weather(choice: SpaceWeatherChoice, period: Period, sent: list[str]) -> SeriesImport:
    if choice.source == FILES_SOURCE:
        bundle = read_space_weather_files(list(choice.files))
        return prepare_space_weather(bundle, period)
    provider = GfzProvider()
    plan = provider.plan(period)
    sent.extend(plan.sent)
    return prepare_space_weather(provider.fetch(plan), period)


def covers(table: pd.DataFrame, period: Period) -> bool:
    """Whether stored space weather has a row for every half hour of ``period``, gaps included."""
    if table.empty:
        return False
    step = pd.Timedelta(minutes=INTERVAL_MINUTES)
    wanted = pd.date_range(period[0].floor(step), period[1].floor(step), freq=step)
    stored = pd.DatetimeIndex(table["time"]).as_unit("ns")
    return bool(wanted.as_unit("ns").isin(stored).all())


def describe_source(series: SeriesImport, texts: TextCatalog) -> list[str]:
    """Where a series comes from and its licence."""
    source = series.bundle.source
    # Files often come without an attribution text; then the line names only the licence.
    key = "wizard.source" if source.attribution else "wizard.source_no_attribution"
    line = texts.text(
        key, label=source.label, attribution=source.attribution, licence=source.licence
    )
    if source.distance_km is not None:
        distance = f"{source.distance_km:.1f}".replace(".", texts.text("report.decimal_separator"))
        line += " " + texts.text("wizard.distance", distance=distance)
    return [line]


def describe_sent(sent: list[str], texts: TextCatalog) -> list[str]:
    """What was sent to get a series, also when the step failed afterwards."""
    return [texts.text("wizard.sent"), *(f"  {item}" for item in sent)] if sent else []


# ─────────────────────────────────────────────────────────────────
#  Deriving: the chosen site, and others the new space weather covers
# ─────────────────────────────────────────────────────────────────


def derive_site(project: ProjectFile, site: str, texts: TextCatalog) -> tuple[bool, list[str]]:
    """Derive the site's measures; a failure keeps the site and says why."""
    try:
        info = project.site_info(site)
        derived = run_derive(project.load_site_inputs(site))
        project.store_derived(site, derived)
    except (FencelensError, ValueError) as error:
        return False, ["", texts.text("wizard.derive_failed", site=site, reason=error)]
    return True, ["", *render_report(derived.report, texts, info)]


def derive_other_sites(project: ProjectFile, job: WizardJob) -> list[str]:
    """Derive again the other sites whose period the new space weather reaches."""
    times = project.load_space_weather()["time"]
    others = [
        site
        for site in project.site_names()
        if site != job.site and overlaps(project.site_period(site), (times.min(), times.max()))
    ]
    if not others:
        return []
    failures = []
    for site in others:
        is_derived, lines = derive_site(project, site, job.texts)
        failures += [] if is_derived else lines
    return ["", job.texts.text("wizard.derived_again", sites=", ".join(others)), *failures]


def overlaps(first: Period, second: Period) -> bool:
    return first[0] <= second[1] and second[0] <= first[1]
