# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — cli.weather                                         ║
# ║  « nothing leaves without --online »                             ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  fencelens-weather and fencelens-spaceweather:                   ║
# ║  fetch, read files, choose and remove sources.                   ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Weather and space weather for the sites of a project.

Usage:
    fencelens-weather dwd --project study.fencelens --site Hilltop --online
    fencelens-weather dwd --project study.fencelens --site Hilltop --station 00433 --online
    fencelens-weather open-meteo --project study.fencelens --site Hilltop --online
    fencelens-weather file --project study.fencelens --site Farm --preset logger.json w_*.csv
    fencelens-weather primary --project study.fencelens --site Hilltop --source "DWD 00433 …"
    fencelens-weather remove --project study.fencelens --site Hilltop --source "DWD 00433 …"
    fencelens-weather list --project study.fencelens
    fencelens-spaceweather gfz --project study.fencelens --online
    fencelens-spaceweather file --project study.fencelens gfz_Hp30.json gfz_ap30.json gfz_Kp.json
    fencelens-spaceweather list --project study.fencelens
    fencelens-spaceweather remove --project study.fencelens --source "GFZ 2026-05-05 to …"

Online fetches happen only with ``--online``; without it the tool says
what it would send and stops.
"""

from __future__ import annotations

import argparse
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
from rich.console import Console

from fencelens.cli.common import EXIT_FAILURE, add_language_option, expand_patterns, print_plain
from fencelens.errors import FencelensError
from fencelens.i18n import TextCatalog
from fencelens.model.project import SPACE_WEATHER_SITE, ProjectFile
from fencelens.model.report import render_report
from fencelens.model.series import SeriesImport
from fencelens.model.series_checks import prepare_space_weather, prepare_weather
from fencelens.model.site import SiteInfo
from fencelens.spaceweather.files import read_space_weather_files
from fencelens.spaceweather.gfz import GfzProvider
from fencelens.weather import ONLINE_PROVIDERS
from fencelens.weather.base import WeatherRequest
from fencelens.weather.file_preset import load_weather_preset
from fencelens.weather.files import read_weather_files

NOTHING_SENT = "Nothing was sent. Add --online to fetch."


def main_weather(argv: list[str] | None = None) -> int:
    """Add weather to a site, choose its primary source, or list sources."""
    args = build_weather_parser().parse_args(argv)
    return run(args, WEATHER_COMMANDS[args.command])


def main_space_weather(argv: list[str] | None = None) -> int:
    """Add space weather (Hp30, ap30, Kp) for the period of all sites."""
    args = build_space_weather_parser().parse_args(argv)
    return run(args, SPACE_WEATHER_COMMANDS[args.command])


@dataclass(frozen=True)
class Session:
    """What a command works with: the open project, the options and the console."""

    project: ProjectFile
    args: argparse.Namespace
    console: Console

    def say(self, text: str) -> None:
        print_plain(self.console, text)

    def show_report(self, series: SeriesImport, site: SiteInfo) -> None:
        source = series.bundle.source
        where = "" if source.distance_km is None else f", {source.distance_km:.1f} km from the site"
        self.say(f"{source.label}{where}. {source.attribution} ({source.licence}).")
        texts = TextCatalog.load(self.args.language)
        self.say("\n".join(render_report(series.report, texts, site)))


def run(args: argparse.Namespace, command: Callable[[Session], None]) -> int:
    """Open the project, run ``command``, print errors without a traceback."""
    console = Console()
    if not args.project.is_file():
        print_plain(console, f"Error: {args.project.name}: no such project file")
        return EXIT_FAILURE
    try:
        with ProjectFile.open(args.project) as project:
            command(Session(project, args, console))
    except FencelensError as error:
        print_plain(console, f"Error: {error}")
        return EXIT_FAILURE
    return 0


def add_online_weather(session: Session) -> None:
    """Fetch weather from DWD or Open-Meteo for one site, if ``--online``."""
    args, project = session.args, session.project
    entry = ONLINE_PROVIDERS[args.command]
    request = WeatherRequest(project.site_info(args.site), *project.site_period(args.site))
    provider = entry.build({option: getattr(args, option) for option in entry.options})
    if not args.online:
        would_send = (
            "\n  ".join(provider.plan(request).sent) if entry.plans_offline else entry.sends
        )
        session.say(f"Would contact {would_send}.\n{NOTHING_SENT}")
        return
    plan = provider.plan(request)
    if plan.label:
        project.validate_new_weather(args.site, plan.label)
    session.say("Sending:\n  " + "\n  ".join(plan.sent))
    bundle = provider.fetch(request, plan)
    store_weather(session, prepare_weather(bundle, (request.start, request.end)))


def add_weather_files(session: Session) -> None:
    """Read weather files through a preset for one site."""
    args = session.args
    bundle = read_weather_files(expand_patterns(args.files), load_weather_preset(args.preset))
    store_weather(session, prepare_weather(bundle, session.project.site_period(args.site)))


def store_weather(session: Session, series: SeriesImport) -> None:
    args, project = session.args, session.project
    project.add_weather(args.site, series)
    if args.primary:
        project.set_primary_weather(args.site, series.bundle.source.label)
    session.show_report(series, project.site_info(args.site))


def set_primary(session: Session) -> None:
    args = session.args
    session.project.set_primary_weather(args.site, args.source)
    session.say(f"{args.source!r} is now the primary weather source of {args.site!r}.")


def remove_source(session: Session) -> None:
    args = session.args
    session.project.remove_weather(args.site, args.source)
    session.say(f"Removed {args.source!r} from {args.site!r}.")


def list_sources(session: Session) -> None:
    sources = session.project.weather_sources()
    if sources.empty:
        session.say("No weather sources yet.")
    for row in sources.itertuples(index=False):
        marker = "*" if row.is_primary else " "
        where = "" if pd.isna(row.distance_km) else f", {row.distance_km:.1f} km"
        session.say(
            f"{marker} {row.site}: {row.label} ({row.provider}{where}, {row.rows} rows,"
            f" {row.licence})"
        )


def add_gfz(session: Session) -> None:
    """Fetch Hp30, ap30 and Kp for the period of all sites, if ``--online``."""
    period = session.project.project_period()
    provider = GfzProvider()
    plan = provider.plan(period)
    if not session.args.online:
        session.say("Would contact " + "; ".join(plan.sent) + f".\n{NOTHING_SENT}")
        return
    session.say("Sending:\n  " + "\n  ".join(plan.sent))
    store_space_weather(session, prepare_space_weather(provider.fetch(plan), period))


def add_space_weather_files(session: Session) -> None:
    bundle = read_space_weather_files(expand_patterns(session.args.files))
    store_space_weather(session, prepare_space_weather(bundle, session.project.project_period()))


def store_space_weather(session: Session, series: SeriesImport) -> None:
    session.project.add_space_weather(series)
    session.show_report(series, SPACE_WEATHER_SITE)


WEATHER_COMMANDS = {
    **dict.fromkeys(ONLINE_PROVIDERS, add_online_weather),
    "file": add_weather_files,
    "primary": set_primary,
    "remove": remove_source,
    "list": list_sources,
}


def remove_space_weather_source(session: Session) -> None:
    session.project.remove_space_weather(session.args.source)
    session.say(f"Removed {session.args.source!r}.")


def list_space_weather_sources(session: Session) -> None:
    sources = session.project.space_weather_sources()
    if sources.empty:
        session.say("No space-weather sources yet.")
    for row in sources.itertuples(index=False):
        session.say(f"{row.label} ({row.provider}, {row.rows} rows, {row.licence})")


SPACE_WEATHER_COMMANDS = {
    "gfz": add_gfz,
    "file": add_space_weather_files,
    "remove": remove_space_weather_source,
    "list": list_space_weather_sources,
}


def build_weather_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="fencelens-weather", description=main_weather.__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, entry in ONLINE_PROVIDERS.items():
        command = add_command(commands, name, f"fetch weather: {entry.title}")
        add_site_options(command)
        command.add_argument("--online", action="store_true", help="really fetch (opt-in)")
        for option, text in entry.options.items():
            command.add_argument(f"--{option}", help=text)
    command = add_command(commands, "file", "read weather files through a preset")
    add_site_options(command)
    command.add_argument("--preset", required=True, type=Path, help="weather preset (JSON)")
    command.add_argument("files", nargs="+", type=Path, help="weather files")
    for name, text in (
        ("primary", "choose the primary weather source of a site"),
        ("remove", "remove a weather source of a site, e.g. to fetch it again"),
    ):
        command = add_command(commands, name, text)
        command.add_argument("--site", required=True, help="site name")
        command.add_argument("--source", required=True, help="source label as listed")
    add_command(commands, "list", "list the weather sources of every site")
    return parser


def build_space_weather_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="fencelens-spaceweather", description=main_space_weather.__doc__
    )
    commands = parser.add_subparsers(dest="command", required=True)
    command = add_command(commands, "gfz", "fetch Hp30, ap30 and Kp from GFZ Potsdam")
    command.add_argument("--online", action="store_true", help="really fetch (opt-in)")
    command = add_command(commands, "file", "read GFZ JSON files or a CSV")
    command.add_argument("files", nargs="+", type=Path, help="space-weather files")
    command = add_command(
        commands, "remove", "remove a space-weather source, e.g. to fetch it again"
    )
    command.add_argument("--source", required=True, help="source label as listed")
    add_command(commands, "list", "list the space-weather sources")
    return parser


def add_command(
    commands: argparse._SubParsersAction, name: str, text: str
) -> argparse.ArgumentParser:
    command = commands.add_parser(name, help=text, description=text)
    command.add_argument("--project", required=True, type=Path, help="project file")
    add_language_option(command)
    return command


def add_site_options(command: argparse.ArgumentParser) -> None:
    command.add_argument("--site", required=True, help="site name")
    command.add_argument(
        "--primary", action="store_true", help="make this the primary source of the site"
    )
