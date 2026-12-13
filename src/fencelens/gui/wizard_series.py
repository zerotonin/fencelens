# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — gui.wizard_series                                   ║
# ║  « nothing sent unless chosen »                                  ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Wizard pages for weather and space                              ║
# ║  weather, built from the provider list.                          ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Wizard pages for weather and space weather.

The first choice on each page adds nothing and sends nothing; an online
source is only used when the user picks it, and the page then says what
it sends. The online choices and their option fields are built from
``ONLINE_PROVIDERS``, so a new provider appears here once it has texts.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QFileDialog,
    QFormLayout,
    QLabel,
    QLineEdit,
    QRadioButton,
    QVBoxLayout,
    QWidget,
    QWizardPage,
)

from fencelens.errors import FencelensError
from fencelens.gui.texts import apply_tips
from fencelens.gui.wizard_files import FileList, describe_page
from fencelens.gui.wizard_job import (
    FILES_SOURCE,
    GFZ_SOURCE,
    NO_SOURCE,
    SpaceWeatherChoice,
    WeatherChoice,
)
from fencelens.i18n import TextCatalog
from fencelens.model.project import ProjectFile
from fencelens.weather import ONLINE_PROVIDERS
from fencelens.weather.file_preset import load_weather_preset

WEATHER_KEY = "wizard.weather"
SPACE_WEATHER_KEY = "wizard.space_weather"
SPACE_WEATHER_SOURCES = (NO_SOURCE, GFZ_SOURCE, FILES_SOURCE)


class SourceChoice(QWidget):
    """One radio button per source; the first is chosen at the start."""

    changed = Signal()

    def __init__(self, texts: TextCatalog, key: str, sources: list[str]) -> None:
        super().__init__()
        self._group = QButtonGroup(self)
        self.radios: dict[str, QRadioButton] = {}
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        for source in sources:
            radio = QRadioButton(texts.text(f"{key}.{source}.label"))
            apply_tips(radio, texts, f"{key}.{source}")
            self._group.addButton(radio)
            column.addWidget(radio)
            self.radios[source] = radio
        self.radios[sources[0]].setChecked(True)
        self._group.buttonToggled.connect(lambda _button, is_on: is_on and self.changed.emit())

    @property
    def chosen(self) -> str:
        return next(source for source, radio in self.radios.items() if radio.isChecked())


def sends_text(texts: TextCatalog, source: str) -> str:
    """What an online source sends, or nothing for files and *none*."""
    is_online = source in ONLINE_PROVIDERS or source == GFZ_SOURCE
    return texts.text(f"wizard.sends.{source}") if is_online else ""


class WeatherPage(QWizardPage):
    """Choose the site's weather: none, an online provider, or files with a preset."""

    def __init__(self, texts: TextCatalog) -> None:
        super().__init__()
        self.texts = texts
        self.preset: Path | None = None
        describe_page(self, texts, "weather")
        self.sources = QLabel(wordWrap=True)
        sources = [NO_SOURCE, *ONLINE_PROVIDERS, FILES_SOURCE]
        self.choice = SourceChoice(texts, WEATHER_KEY, sources)
        self.choice.changed.connect(self._update)
        self.options = build_option_fields(texts)
        self.files = FileList(texts, "wizard.weather_files")
        self.files.add_button("wizard.preset", self._choose_preset)
        self.files.changed.connect(self._update)
        self.primary = QCheckBox(texts.text("wizard.primary.label"))
        apply_tips(self.primary, texts, "wizard.primary")
        self.preset_name = QLabel()
        self.sends, self.problem = QLabel(wordWrap=True), QLabel(wordWrap=True)
        self._lay_out()
        self._update()

    def initializePage(self) -> None:  # noqa: N802
        labels = read_weather_labels(self.wizard().project_path, self.wizard().site_name)
        self.sources.setText(describe_weather_sources(self.texts, labels))
        self.primary.setVisible(bool(labels))
        self.primary.setChecked(False)

    def isComplete(self) -> bool:  # noqa: N802
        return not self.problem.text()

    def choice_made(self) -> WeatherChoice:
        source = self.choice.chosen
        options = {
            option: field.text().strip() or None
            for (provider, option), field in self.options.items()
            if provider == source
        }
        # Not isVisible(): the wizard hides this page once it moves on, before the job is built.
        is_primary = not self.primary.isHidden() and self.primary.isChecked()
        return WeatherChoice(source, options, tuple(self.files.paths), self.preset, is_primary)

    def _lay_out(self) -> None:
        options = QFormLayout()
        for (provider, option), field in self.options.items():
            options.addRow(self.texts.text(f"{option_key(provider, option)}.label"), field)
        column = QVBoxLayout(self)
        column.addWidget(self.sources)
        column.addWidget(self.choice)
        column.addLayout(options)
        for widget in (self.files, self.preset_name, self.primary, self.sends, self.problem):
            column.addWidget(widget)

    def _choose_preset(self) -> None:
        name, _ = QFileDialog.getOpenFileName(
            self, self.texts.text("wizard.preset.label"), "", "*.json"
        )
        if name:
            self.preset = Path(name)
            self._update()

    def _update(self) -> None:
        source = self.choice.chosen
        for (provider, _option), field in self.options.items():
            field.setEnabled(provider == source)
        self.files.setEnabled(source == FILES_SOURCE)
        self.primary.setEnabled(source != NO_SOURCE)
        self.sends.setText(sends_text(self.texts, source))
        is_files = source == FILES_SOURCE
        preset = self.preset.name if self.preset and is_files else ""
        chosen = self.texts.text("wizard.preset_chosen", preset=preset) if preset else ""
        self.preset_name.setText(chosen)
        self.problem.setText(
            check_weather_files(self.texts, self.files.paths, self.preset) if is_files else ""
        )
        self.completeChanged.emit()


def build_option_fields(texts: TextCatalog) -> dict[tuple[str, str], QLineEdit]:
    """One field per option of every online provider, keyed by provider and option."""
    fields = {}
    for provider, entry in ONLINE_PROVIDERS.items():
        for option in entry.options:
            field = QLineEdit()
            apply_tips(field, texts, option_key(provider, option))
            fields[provider, option] = field
    return fields


def option_key(provider: str, option: str) -> str:
    """The text key of a provider's option; two providers may use the same option name."""
    return f"wizard.weather_option.{provider}.{option}"


def check_weather_files(texts: TextCatalog, paths: list[Path], preset: Path | None) -> str:
    """What is missing before weather files can be read, or nothing."""
    if not paths:
        return texts.text("wizard.no_weather_files")
    if preset is None:
        return texts.text("wizard.no_preset")
    try:
        load_weather_preset(preset)
    except (FencelensError, OSError) as error:
        return texts.text("wizard.preset_invalid", preset=preset.name, reason=error)
    return ""


def read_weather_labels(project: Path, site: str) -> list[tuple[str, bool]]:
    """The weather sources the site already has, with their primary flag."""
    if not project.is_file():
        return []
    try:
        with ProjectFile.open(project) as opened:
            sources = opened.weather_sources()
    except FencelensError:
        return []
    rows = sources[sources["site"] == site]
    return [(row.label, bool(row.is_primary)) for row in rows.itertuples(index=False)]


def describe_weather_sources(texts: TextCatalog, labels: list[tuple[str, bool]]) -> str:
    if not labels:
        return texts.text("wizard.weather_none_yet")
    primary = texts.text("wizard.weather_primary_mark")
    names = ", ".join(f"{label} {primary}" if is_primary else label for label, is_primary in labels)
    return texts.text("wizard.weather_has", sources=names)


class SpaceWeatherPage(QWizardPage):
    """Choose space weather: none, GFZ online, or files. Starting the run is final."""

    def __init__(self, texts: TextCatalog) -> None:
        super().__init__()
        self.texts = texts
        describe_page(self, texts, "space_weather")
        # The run page has no Back, so the import never runs twice.
        self.setCommitPage(True)
        self.stored = QLabel(wordWrap=True)
        self.choice = SourceChoice(texts, SPACE_WEATHER_KEY, list(SPACE_WEATHER_SOURCES))
        self.choice.changed.connect(self._update)
        self.files = FileList(texts, "wizard.space_weather_files")
        self.files.changed.connect(self._update)
        self.sends, self.problem = QLabel(wordWrap=True), QLabel(wordWrap=True)
        column = QVBoxLayout(self)
        for widget in (self.stored, self.choice, self.files, self.sends, self.problem):
            column.addWidget(widget)
        self._update()

    def initializePage(self) -> None:  # noqa: N802
        span = read_space_weather_span(self.wizard().project_path)
        self.stored.setText(describe_space_weather_span(self.texts, span))

    def isComplete(self) -> bool:  # noqa: N802
        return not self.problem.text()

    def choice_made(self) -> SpaceWeatherChoice:
        return SpaceWeatherChoice(self.choice.chosen, tuple(self.files.paths))

    def _update(self) -> None:
        source = self.choice.chosen
        self.files.setEnabled(source == FILES_SOURCE)
        self.sends.setText(sends_text(self.texts, source))
        is_missing = source == FILES_SOURCE and not self.files.paths
        self.problem.setText(self.texts.text("wizard.no_space_weather_files") if is_missing else "")
        self.completeChanged.emit()


def read_space_weather_span(project: Path) -> tuple[pd.Timestamp, pd.Timestamp] | None:
    """First and last time of the project's space weather, if it has any."""
    if not project.is_file():
        return None
    try:
        with ProjectFile.open(project) as opened:
            times = opened.load_space_weather()["time"]
    except FencelensError:
        return None
    return None if times.empty else (times.min(), times.max())


def describe_space_weather_span(
    texts: TextCatalog, span: tuple[pd.Timestamp, pd.Timestamp] | None
) -> str:
    if span is None:
        return texts.text("wizard.space_weather_none_yet")
    date_format = texts.text("report.date_format")
    first, last = (f"{time:{date_format}}" for time in span)
    return texts.text("wizard.space_weather_has", first=first, last=last)
