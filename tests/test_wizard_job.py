# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_wizard_job                                     ║
# ║  « what the run adds, and what it sends »                        ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Collar import, weather, space weather and                       ║
# ║  derive; failures keep the site.                                 ║
# ╚══════════════════════════════════════════════════════════════════╝
"""The wizard's run: collar files, weather and space weather, derive, without Qt."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pandas as pd
import pytest

from conftest import vendor_files
from fencelens.errors import FetchError, ImportFormatError, ProjectFileError
from fencelens.gui import wizard_job
from fencelens.gui.wizard_job import (
    FILES_SOURCE,
    GFZ_SOURCE,
    SpaceWeatherChoice,
    WeatherChoice,
    WizardJob,
    covers,
    run_wizard_job,
)
from fencelens.i18n import TextCatalog
from fencelens.importers.pipeline import ImportRequest
from fencelens.model.project import ProjectFile
from fencelens.model.site import SiteInfo
from fencelens.spaceweather import gfz
from fencelens.weather import ONLINE_PROVIDERS, open_meteo
from series_data import GFZ_PAYLOADS, write_gfz_files
from test_weather_conformance import FAKES

TEXTS = TextCatalog.load("en")


def quiet(*_args: object) -> None:
    """A progress callback that ignores progress."""


def new_site(project: Path, paths: list[Path], **choices: object) -> WizardJob:
    request = ImportRequest(paths, SiteInfo("Hilltop", "Europe/Berlin"))
    return WizardJob(project, "Hilltop", TEXTS, request, **choices)


@pytest.fixture
def fake_gfz(monkeypatch):
    sent = []

    def answer(url: str) -> str:
        sent.append(url)
        index = url.rsplit("index=", 1)[1]
        return json.dumps(GFZ_PAYLOADS[index])

    monkeypatch.setattr(gfz, "fetch_text", answer)
    return sent


def test_with_the_default_choices_the_site_is_derived_and_nothing_is_sent(tmp_path, offline):
    project = tmp_path / "new.fencelens"
    stages = []
    outcome = run_wizard_job(
        new_site(project, vendor_files("monil")), lambda stage, _f: stages.append(stage)
    )
    assert outcome.site == "Hilltop" and outcome.is_derived
    assert "derive" in stages and "weather" not in stages and "space_weather" not in stages
    assert any(
        "no space weather for the whole period of site Hilltop" in line for line in outcome.lines
    )
    with ProjectFile.open(project) as opened:
        assert opened.site_names() == ["Hilltop"]
        assert opened.weather_sources().empty and opened.space_weather_sources().empty
        assert not opened.load_derived("Hilltop", "fence_periods").empty


def test_a_failed_import_removes_a_new_project_but_keeps_an_old_one(tmp_path, project_path):
    notes = tmp_path / "notes.csv"
    notes.write_text("a,b\n1,2\n", encoding="utf-8")
    new = tmp_path / "new.fencelens"
    with pytest.raises(ImportFormatError):
        run_wizard_job(new_site(new, [notes]), quiet)
    assert not new.exists()
    with pytest.raises(ImportFormatError):
        run_wizard_job(new_site(project_path, [notes]), quiet)
    assert project_path.exists()


def test_a_failed_derive_keeps_the_stored_site(tmp_path, monkeypatch):
    def fail(_inputs):
        raise ValueError("site Hilltop has no positions")

    monkeypatch.setattr(wizard_job, "run_derive", fail)
    project = tmp_path / "new.fencelens"
    outcome = run_wizard_job(new_site(project, vendor_files("monil")), quiet)
    assert not outcome.is_derived and "Hilltop is stored" in outcome.lines[-1]
    assert "no positions" in outcome.lines[-1]
    with ProjectFile.open(project) as opened:
        assert opened.site_names() == ["Hilltop"]


@pytest.mark.parametrize("provider", list(ONLINE_PROVIDERS))
def test_every_online_provider_adds_weather_and_the_report_says_what_was_sent(
    tmp_path, monkeypatch, provider
):
    requested = FAKES[provider](monkeypatch, is_broken=False)
    project = tmp_path / "new.fencelens"
    weather = WeatherChoice(provider, dict.fromkeys(ONLINE_PROVIDERS[provider].options))
    outcome = run_wizard_job(new_site(project, vendor_files("monil"), weather=weather), quiet)
    assert outcome.is_derived and requested
    sent = outcome.lines.index("Sent:")
    assert outcome.lines[sent + 1].startswith("  ") and outcome.lines[sent - 1].startswith("From ")
    with ProjectFile.open(project) as opened:
        sources = opened.weather_sources()
        assert list(sources["site"]) == ["Hilltop"] and sources["is_primary"].all()
        assert not opened.load_weather("Hilltop").empty


def test_weather_files_are_read_through_the_preset_and_nothing_is_sent(tmp_path, offline, logger):
    preset, data = logger
    project = tmp_path / "new.fencelens"
    weather = WeatherChoice(FILES_SOURCE, files=(data,), preset=preset)
    outcome = run_wizard_job(new_site(project, vendor_files("monil"), weather=weather), quiet)
    assert "Sent:" not in outcome.lines
    with ProjectFile.open(project) as opened:
        assert list(opened.weather_sources()["label"]) == ["w.csv"]


def test_a_failed_fetch_keeps_the_site_says_why_and_still_derives(tmp_path, monkeypatch):
    def unreachable(_url):
        raise FetchError("archive-api.open-meteo.com cannot be reached")

    monkeypatch.setattr(open_meteo, "fetch_text", unreachable)
    project = tmp_path / "new.fencelens"
    weather = WeatherChoice("open-meteo")
    outcome = run_wizard_job(new_site(project, vendor_files("monil"), weather=weather), quiet)
    failed = [line for line in outcome.lines if "could not be added to site Hilltop" in line]
    assert failed and "cannot be reached" in failed[0] and outcome.is_derived
    with ProjectFile.open(project) as opened:
        assert opened.site_names() == ["Hilltop"] and opened.weather_sources().empty


def test_space_weather_comes_from_gfz_or_files_for_the_site_period(tmp_path, fake_gfz):
    project = tmp_path / "new.fencelens"
    online = SpaceWeatherChoice(GFZ_SOURCE)
    outcome = run_wizard_job(new_site(project, vendor_files("monil"), space_weather=online), quiet)
    assert len(fake_gfz) == 3 and all("2026-05-20" in url for url in fake_gfz)
    assert any(line.startswith("From GFZ") for line in outcome.lines)
    files = SpaceWeatherChoice(FILES_SOURCE, tuple(write_gfz_files(tmp_path)))
    again = WizardJob(project, "Hilltop", TEXTS, space_weather=files)
    run_wizard_job(again, quiet)
    with ProjectFile.open(project) as opened:
        assert len(opened.space_weather_sources()) == 2


def test_weather_for_a_site_already_in_the_project_can_become_primary(
    project_path, monkeypatch, logger
):
    FAKES["open-meteo"](monkeypatch, is_broken=False)
    first = WizardJob(project_path, "Demo", TEXTS, weather=WeatherChoice("open-meteo"))
    run_wizard_job(first, quiet)
    preset, data = logger
    files = WeatherChoice(FILES_SOURCE, files=(data,), preset=preset, is_primary=True)
    outcome = run_wizard_job(WizardJob(project_path, "Demo", TEXTS, weather=files), quiet)
    assert outcome.is_derived
    with ProjectFile.open(project_path) as opened:
        sources = opened.weather_sources().set_index("label")
        assert opened.site_names() == ["Demo"] and len(sources) == 2
        assert sources.loc["w.csv", "is_primary"] and not sources["is_primary"].drop("w.csv").any()
        assert not opened.load_derived("Demo", "daily_measures").empty


def test_space_weather_covers_a_period_only_from_its_start_to_its_end():
    times = pd.date_range("2026-06-01T00:00Z", "2026-06-01T23:30Z", freq="30min")
    table = pd.DataFrame({"time": times})
    day = (pd.Timestamp("2026-06-01T00:00Z"), pd.Timestamp("2026-06-01T23:59Z"))
    assert covers(table, day)
    assert not covers(table, (day[0] - pd.Timedelta(minutes=1), day[1]))
    assert not covers(table, (day[0], day[1] + pd.Timedelta(hours=1)))
    assert not covers(table.iloc[:0], day)


def write_hp30_csv(path: Path, first: str, last: str) -> Path:
    times = pd.date_range(first, last, freq="30min")
    path.write_text(
        "time,hp30\n" + "".join(f"{t.isoformat()},1.0\n" for t in times), encoding="utf-8"
    )
    return path


def test_derive_runs_last_so_the_measures_hold_the_new_weather(tmp_path, monkeypatch):
    FAKES["open-meteo"](monkeypatch, is_broken=False)
    project, stages = tmp_path / "new.fencelens", []
    weather = WeatherChoice("open-meteo")
    job = new_site(project, vendor_files("monil"), weather=weather)
    run_wizard_job(job, lambda stage, _f: stages.append(stage))
    assert stages.index("weather") < stages.index("derive")
    with ProjectFile.open(project) as opened:
        daily = opened.load_derived("Hilltop", "daily_measures")
    assert daily["air_temp_mean"].notna().any()


def test_what_was_sent_is_reported_also_when_the_fetch_fails(tmp_path, monkeypatch):
    def broken(_url):
        raise FetchError("archive-api.open-meteo.com answered 500")

    monkeypatch.setattr(open_meteo, "fetch_text", broken)
    job = new_site(
        tmp_path / "new.fencelens", vendor_files("monil"), weather=WeatherChoice("open-meteo")
    )
    lines = run_wizard_job(job, quiet).lines
    sent = lines.index("Sent:")
    assert "answered 500" in lines[sent - 1] and "rounded" in lines[sent + 1]


def test_a_failed_plan_still_says_what_may_have_been_sent(tmp_path, monkeypatch):
    FAKES["dwd"](monkeypatch, is_broken=False)
    weather = WeatherChoice("dwd", {"station": "99999"})
    lines = run_wizard_job(
        new_site(tmp_path / "n.fencelens", vendor_files("monil"), weather=weather), quiet
    ).lines
    sent = lines.index("Sent:")
    assert "99999" in lines[sent - 1] and ONLINE_PROVIDERS["dwd"].sends in lines[sent + 1]


def test_a_source_the_site_has_is_named_and_not_added_again(project_path, logger, offline):
    preset, data = logger
    job = WizardJob(
        project_path,
        "Demo",
        TEXTS,
        weather=WeatherChoice(FILES_SOURCE, files=(data,), preset=preset),
    )
    run_wizard_job(job, quiet)
    lines = run_wizard_job(job, quiet).lines
    assert any("already has weather from w.csv, so nothing was added" in line for line in lines)
    assert not any("start the wizard again and choose" in line for line in lines)


def test_a_web_page_saved_as_weather_file_is_named(project_path, logger, offline, tmp_path):
    preset, _data = logger
    page = tmp_path / "weather.csv"
    page.write_text("<!DOCTYPE html><html>Login</html>", encoding="utf-8")
    choice = WeatherChoice(FILES_SOURCE, files=(page,), preset=preset)
    lines = run_wizard_job(WizardJob(project_path, "Demo", TEXTS, weather=choice), quiet).lines
    assert any("weather.csv: this is a web page (HTML)" in line for line in lines)


def test_an_unexpected_error_after_the_import_keeps_the_site_and_still_derives(
    tmp_path, monkeypatch, offline
):
    def crash(*_args):
        raise RuntimeError("disk on fire")

    monkeypatch.setattr(wizard_job, "load_space_weather", crash)
    project = tmp_path / "new.fencelens"
    files = SpaceWeatherChoice(FILES_SOURCE, (tmp_path / "x.csv",))
    outcome = run_wizard_job(new_site(project, vendor_files("monil"), space_weather=files), quiet)
    assert outcome.is_derived and any("stopped: disk on fire" in line for line in outcome.lines)


def test_a_project_file_gone_before_the_run_is_not_created_again(tmp_path):
    gone = tmp_path / "gone.fencelens"
    with pytest.raises(ProjectFileError, match="no longer exists"):
        run_wizard_job(WizardJob(gone, "Demo", TEXTS), quiet)
    assert not gone.exists()


@pytest.mark.skipif(sys.platform == "win32" or os.geteuid() == 0, reason="POSIX, not root")
def test_a_read_only_project_gives_a_message_not_a_database_error(project_path, logger, offline):
    preset, data = logger
    choice = WeatherChoice(FILES_SOURCE, files=(data,), preset=preset)
    project_path.chmod(0o400)
    try:
        lines = run_wizard_job(WizardJob(project_path, "Demo", TEXTS, weather=choice), quiet).lines
    finally:
        project_path.chmod(0o600)
    failed = [line for line in lines if "could not be added" in line]
    assert failed and "check that the project file is writable" in failed[0]


def test_gfz_is_not_fetched_again_for_a_period_already_covered(tmp_path, fake_gfz, offline):
    project = tmp_path / "new.fencelens"
    covering = write_hp30_csv(tmp_path / "sw.csv", "2026-05-20T00:00Z", "2026-06-02T00:00Z")
    files = SpaceWeatherChoice(FILES_SOURCE, (covering,))
    run_wizard_job(new_site(project, vendor_files("monil"), space_weather=files), quiet)
    again = WizardJob(project, "Hilltop", TEXTS, space_weather=SpaceWeatherChoice(GFZ_SOURCE))
    lines = run_wizard_job(again, quiet).lines
    assert fake_gfz == [] and any("so nothing was fetched" in line for line in lines)


def test_new_space_weather_derives_the_other_sites_it_reaches_again(
    project_path, tmp_path, offline
):
    covering = write_hp30_csv(tmp_path / "sw.csv", "2026-05-20T00:00Z", "2026-06-02T00:00Z")
    files = SpaceWeatherChoice(FILES_SOURCE, (covering,))
    lines = run_wizard_job(
        new_site(project_path, vendor_files("monil"), space_weather=files), quiet
    ).lines
    assert any(line.startswith("Derived again") and "Demo" in line for line in lines)
    with ProjectFile.open(project_path) as opened:
        assert opened.load_derived("Demo", "daily_measures")["hp30_max"].notna().any()


def test_a_gap_between_stored_blocks_is_not_covered():
    first = pd.date_range("2026-06-01T00:00Z", "2026-06-01T05:30Z", freq="30min")
    second = pd.date_range("2026-06-01T12:00Z", "2026-06-01T23:30Z", freq="30min")
    table = pd.DataFrame({"time": first.append(second)})
    assert not covers(table, (pd.Timestamp("2026-06-01T04:00Z"), pd.Timestamp("2026-06-01T13:00Z")))
    assert covers(table, (pd.Timestamp("2026-06-01T12:10Z"), pd.Timestamp("2026-06-01T20:00Z")))


def test_a_file_without_attribution_names_only_its_licence(project_path, tmp_path, offline):
    covering = write_hp30_csv(tmp_path / "sw.csv", "2026-05-20T00:00Z", "2026-06-02T00:00Z")
    choice = SpaceWeatherChoice(FILES_SOURCE, (covering,))
    lines = run_wizard_job(
        WizardJob(project_path, "Demo", TEXTS, space_weather=choice), quiet
    ).lines
    source = next(line for line in lines if line.startswith("From sw.csv"))
    assert source.startswith("From sw.csv (unknown") and "  " not in source
