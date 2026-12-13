# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_wizard_series                                  ║
# ║  « the first choice sends nothing »                              ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Weather and space-weather pages: choices,                       ║
# ║  what is sent, what is missing.                                  ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Weather and space-weather pages: choices, what is sent, what is missing."""

from __future__ import annotations

import pytest

from fencelens.gui.import_wizard import ImportWizard
from fencelens.gui.wizard_job import FILES_SOURCE, GFZ_SOURCE, NO_SOURCE, WizardJob, run_wizard_job
from fencelens.gui.wizard_series import option_key
from fencelens.i18n import TextCatalog
from fencelens.weather import ONLINE_PROVIDERS
from test_weather_conformance import FAKES

TEXTS = TextCatalog.load("en")


@pytest.fixture
def wizard(qapp, project_path):
    dialog = ImportWizard(TEXTS, project_path, None)
    dialog.site_page.initializePage()
    dialog.site_page.existing_site.setChecked(True)
    yield dialog
    dialog.deleteLater()


def test_the_first_choice_adds_and_sends_nothing(wizard):
    for page in (wizard.weather_page, wizard.space_weather_page):
        assert page.choice.chosen == NO_SOURCE and page.isComplete()
        assert page.sends.text() == ""
    assert wizard.build_job().weather.source == NO_SOURCE


@pytest.mark.parametrize("provider", list(ONLINE_PROVIDERS))
def test_choosing_an_online_provider_says_what_it_sends(wizard, provider):
    page = wizard.weather_page
    page.choice.radios[provider].click()
    assert page.choice.chosen == provider and page.isComplete()
    assert page.sends.text().startswith("Sends to ") and "IP address" in page.sends.text()
    for (owner, _option), field in page.options.items():
        assert field.isEnabled() == (owner == provider)


def test_the_dwd_station_field_reaches_the_job(wizard):
    page = wizard.weather_page
    page.choice.radios["dwd"].click()
    page.options["dwd", "station"].setText(" 00433 ")
    assert wizard.build_job().weather.options == {"station": "00433"}
    page.options["dwd", "station"].setText("")
    assert wizard.build_job().weather.options == {"station": None}


def test_weather_files_need_files_and_a_working_preset(wizard, logger, tmp_path):
    page, (preset, data) = wizard.weather_page, logger
    page.choice.radios[FILES_SOURCE].click()
    assert not page.isComplete() and "weather files" in page.problem.text()
    page.files.set_paths([data])
    assert not page.isComplete() and "preset" in page.problem.text()
    broken = tmp_path / "broken.json"
    broken.write_text("{", encoding="utf-8")
    page.preset = broken
    page.files.set_paths([data])
    assert not page.isComplete() and "broken.json" in page.problem.text()
    page.preset = preset
    page.files.set_paths([data])
    assert page.isComplete() and page.sends.text() == ""
    weather = wizard.build_job().weather
    assert weather.files == (data,) and weather.preset == preset


def test_primary_is_offered_only_when_the_site_has_weather(wizard, monkeypatch):
    page = wizard.weather_page
    page.initializePage()
    assert "no weather yet" in page.sources.text() and page.primary.isHidden()
    FAKES["open-meteo"](monkeypatch, is_broken=False)
    job = wizard.build_job()
    weather = type(job.weather)("open-meteo")
    run_wizard_job(WizardJob(job.project, "Demo", TEXTS, weather=weather), lambda *_: None)
    page.initializePage()
    assert "(primary)" in page.sources.text() and not page.primary.isHidden()


def test_space_weather_page_names_the_stored_period_and_the_missing_files(wizard, tmp_path):
    page = wizard.space_weather_page
    page.initializePage()
    assert page.stored.text() == "The project has no space weather yet."
    page.choice.radios[GFZ_SOURCE].click()
    assert "kp.gfz.de" in page.sends.text() and page.isComplete()
    page.choice.radios[FILES_SOURCE].click()
    assert not page.isComplete() and page.sends.text() == ""
    page.files.set_paths([tmp_path / "gfz_Hp30.json"])
    assert page.isComplete() and wizard.build_job().space_weather.source == FILES_SOURCE


def test_every_online_provider_has_wizard_texts_in_both_languages():
    for language in ("en", "de"):
        texts = TextCatalog.load(language)
        keys = texts.text_keys()
        for provider, entry in ONLINE_PROVIDERS.items():
            assert f"wizard.weather.{provider}.label" in keys, (language, provider)
            assert f"wizard.sends.{provider}" in keys, (language, provider)
            for option in entry.options:
                assert f"{option_key(provider, option)}.label" in keys, (language, option)


def test_ticking_primary_reaches_the_job_after_the_page_is_left(wizard, monkeypatch, logger):
    FAKES["open-meteo"](monkeypatch, is_broken=False)
    weather = type(wizard.build_job().weather)("open-meteo")
    run_wizard_job(WizardJob(wizard.project_path, "Demo", TEXTS, weather=weather), lambda *_: None)
    wizard.show()
    wizard.next()
    wizard.site_page.existing_site.setChecked(True)
    wizard.next()
    page, (preset, data) = wizard.weather_page, logger
    assert wizard.currentPage() is page and not page.primary.isHidden()
    page.choice.radios[FILES_SOURCE].click()
    page.preset = preset
    page.files.set_paths([data])
    page.primary.setChecked(True)
    wizard.next()
    assert wizard.currentPage() is wizard.space_weather_page and not page.isVisible()
    assert wizard.build_job().weather.is_primary


def test_primary_and_the_preset_name_follow_the_choice(wizard, logger):
    page, (preset, data) = wizard.weather_page, logger
    assert not page.primary.isEnabled()
    page.choice.radios[FILES_SOURCE].click()
    assert page.primary.isEnabled() and page.preset_name.text() == ""
    page.preset = preset
    page.files.set_paths([data])
    assert page.preset_name.text() == f"Preset: {preset.name}"


@pytest.mark.parametrize("language", ["en", "de"])
def test_the_wizard_help_links_every_online_provider(language):
    from fencelens.help_catalog import HelpCatalog

    page = HelpCatalog().load_page(language, "import").markdown
    for entry in ONLINE_PROVIDERS.values():
        assert f"(weather/{entry.build({}).name}.md)" in page, entry.title
