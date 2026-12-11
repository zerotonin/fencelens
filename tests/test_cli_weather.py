# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_cli_weather                                    ║
# ║  « dry runs send nothing »                                       ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Weather and space-weather commands end to end.                  ║
# ╚══════════════════════════════════════════════════════════════════╝
"""fencelens-weather and fencelens-spaceweather: dry runs, files, sources."""

from __future__ import annotations

import dataclasses
import json

import pytest

from fake_dwd import FakeDwd
from fencelens.cli import weather as cli
from fencelens.cli.common import EXIT_FAILURE
from fencelens.cli.data import main_report
from fencelens.errors import FetchError
from fencelens.model.project import ProjectFile
from fencelens.model.series_checks import prepare_weather
from fencelens.weather import ONLINE_PROVIDERS
from series_data import weather_bundle, write_gfz_files

LOGGER = (
    "t,temp,rh\n"
    "2026-06-01T08:00:00Z,15,80\n"
    "2026-06-01T08:10:00Z,16,79\n"
    "2026-06-01T08:20:00Z,99,78\n"
)


@pytest.fixture
def offline(monkeypatch):
    """Any attempt to go online fails the test."""

    def refuse(*_args, **_kwargs):
        raise AssertionError("tried to go online")

    monkeypatch.setattr("urllib.request.OpenerDirector.open", refuse)


@pytest.fixture
def logger(tmp_path):
    data = tmp_path / "w.csv"
    data.write_text(LOGGER, encoding="utf-8")
    preset = tmp_path / "logger.json"
    preset.write_text(
        json.dumps({"columns": {"time": "t", "air_temp": "temp", "rel_humidity": "rh"}}),
        encoding="utf-8",
    )
    return preset, data


def run_weather(*argv):
    return cli.main_weather([*argv, "--language", "en"])


@pytest.mark.parametrize("provider", list(ONLINE_PROVIDERS))
def test_without_online_nothing_is_sent(project_path, offline, capsys, provider):
    assert run_weather(provider, "--project", str(project_path), "--site", "Demo") == 0
    out = capsys.readouterr().out
    assert "Nothing was sent" in out and "Would contact" in out


def test_gfz_dry_run_names_the_period(project_path, offline, capsys):
    assert cli.main_space_weather(["gfz", "--project", str(project_path)]) == 0
    assert "kp.gfz.de: the period 2026-06-01 to 2026-06-02" in capsys.readouterr().out


def test_a_weather_file_is_imported_with_its_report(project_path, logger, capsys):
    preset, data = logger
    code = run_weather(
        "file", "--project", str(project_path), "--site", "Demo", "--preset", str(preset), str(data)
    )
    out = capsys.readouterr().out
    assert code == 0
    assert "Import report: Demo (w.csv" in out
    assert "Values outside the possible range" in out and "air temperature (°C): 1" in out
    with ProjectFile.open(project_path) as project:
        assert project.load_weather("Demo")["air_temp"].tolist()[:2] == [15.0, 16.0]


def test_sources_are_listed_switched_and_removed(project_path, logger, capsys):
    preset, data = logger
    base = ["--project", str(project_path), "--site", "Demo"]
    run_weather("file", *base, "--preset", str(preset), str(data))
    with ProjectFile.open(project_path) as project:
        project.add_weather(
            "Demo", prepare_weather(weather_bundle("Station B"), project.site_period("Demo"))
        )
    capsys.readouterr()
    assert run_weather("primary", *base, "--source", "Station B") == 0
    run_weather("list", "--project", str(project_path))
    listed = capsys.readouterr().out
    assert "* Demo: Station B (test, 2.0 km, 6 rows" in listed
    assert "  Demo: w.csv (weather_file, 3 rows" in listed
    assert run_weather("remove", *base, "--source", "Station B") == 0
    run_weather("list", "--project", str(project_path))
    assert "* Demo: w.csv" in capsys.readouterr().out


def test_an_empty_list_says_so(project_path, capsys):
    run_weather("list", "--project", str(project_path))
    assert "No weather sources yet." in capsys.readouterr().out


def test_space_weather_files_and_the_report_command(project_path, tmp_path, capsys):
    paths = [str(path) for path in write_gfz_files(tmp_path)]
    assert (
        cli.main_space_weather(["file", "--project", str(project_path), *paths, "--language", "en"])
        == 0
    )
    capsys.readouterr()
    assert main_report([str(project_path), "--language", "en"]) == 0
    out = capsys.readouterr().out
    assert "Import report: Demo (fake" in out
    assert "Import report: space weather (gfz_Hp30.json, gfz_Kp.json, gfz_ap30.json" in out


def test_online_fetch_errors_end_with_a_message(project_path, monkeypatch, capsys):
    def unreachable(_url):
        raise FetchError("opendata.dwd.de cannot be reached (no route)")

    monkeypatch.setattr("fencelens.weather.dwd.fetch_bytes", unreachable)
    code = run_weather("dwd", "--project", str(project_path), "--site", "Demo", "--online")
    assert code == EXIT_FAILURE
    assert "Error: opendata.dwd.de cannot be reached" in capsys.readouterr().out


def test_unknown_sites_and_missing_projects_end_with_a_message(project_path, tmp_path, capsys):
    assert run_weather("dwd", "--project", str(project_path), "--site", "Nowhere") == EXIT_FAILURE
    assert (
        run_weather("primary", "--project", str(project_path), "--site", "Nowhere", "--source", "x")
        == EXIT_FAILURE
    )
    assert "Nowhere" in capsys.readouterr().out
    assert run_weather("list", "--project", str(tmp_path / "missing.fencelens")) == EXIT_FAILURE
    assert "no such project file" in capsys.readouterr().out


def test_provider_options_come_from_the_registry(project_path, monkeypatch, capsys):
    built = {}

    def fake_build(options):
        built.update(options)
        raise FetchError("stop before fetching")

    entry = ONLINE_PROVIDERS["dwd"]
    monkeypatch.setitem(ONLINE_PROVIDERS, "dwd", dataclasses.replace(entry, build=fake_build))
    args = ("dwd", "--project", str(project_path), "--site", "Demo", "--station", "433", "--online")
    assert run_weather(*args) == EXIT_FAILURE
    assert built == {"station": "433"}
    assert ONLINE_PROVIDERS["open-meteo"].build({}).name == "open_meteo"


def test_space_weather_sources_are_listed_and_removed(project_path, tmp_path, capsys):
    paths = [str(path) for path in write_gfz_files(tmp_path)]
    base = ["--project", str(project_path)]
    cli.main_space_weather(["file", *base, *paths])
    capsys.readouterr()
    cli.main_space_weather(["list", *base])
    label = "gfz_Hp30.json, gfz_Kp.json, gfz_ap30.json"
    assert f"{label} (space_weather_file, 14 rows" in capsys.readouterr().out
    assert cli.main_space_weather(["remove", *base, "--source", label]) == 0
    cli.main_space_weather(["list", *base])
    assert "No space-weather sources yet." in capsys.readouterr().out


def test_open_meteo_dry_run_shows_the_rounded_position(project_path, offline, capsys):
    assert run_weather("open-meteo", "--project", str(project_path), "--site", "Demo") == 0
    out = capsys.readouterr().out
    assert "position 50.0, 10.0 (rounded) and dates" in out and "Nothing was sent" in out


def test_a_repeated_dwd_fetch_is_refused_before_downloading(project_path, monkeypatch, capsys):
    fake = FakeDwd()
    monkeypatch.setattr("fencelens.weather.dwd.fetch_bytes", fake.fetch_bytes)
    monkeypatch.setattr("fencelens.weather.dwd.fetch_text", fake.fetch_text)
    with ProjectFile.open(project_path) as project:
        project.add_weather(
            "Demo",
            prepare_weather(weather_bundle("DWD 00001 Musterdorf"), project.site_period("Demo")),
        )
    code = run_weather("dwd", "--project", str(project_path), "--site", "Demo", "--online")
    assert code == EXIT_FAILURE
    assert "already has weather from 'DWD 00001 Musterdorf'" in capsys.readouterr().out
    assert not any(url.endswith(".zip") for url in fake.requested)
