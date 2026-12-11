# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — cli                                                 ║
# ║  « import and report without the GUI »                           ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  fencelens-import and fencelens-report.                          ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Command-line import and report, for batch work and testing without the GUI.

Usage:
    fencelens-import --project study.fencelens --site Bollewick b26_*.csv
    fencelens-import --project study.fencelens --site Farm --mapping logger.json *.csv
    fencelens-report study.fencelens --language de
"""

from __future__ import annotations

import argparse
import locale
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from rich.console import Console
from rich.progress import BarColumn, Progress, SpinnerColumn, TextColumn, TimeElapsedColumn

from fencelens.constants import DEFAULT_TIME_ZONE, LANGUAGES, PROJECT_SUFFIX
from fencelens.errors import FencelensError
from fencelens.i18n import TextCatalog, pick_language
from fencelens.importers import build_mapped_importer
from fencelens.importers.pipeline import ImportRequest, run_import
from fencelens.model.project import ImportResult, ProjectFile
from fencelens.model.report import render_report
from fencelens.model.site import SiteInfo

EXIT_FAILURE = 2
STAGES = {
    "read": "Reading files",
    "check": "Checking",
    "write_fixes": "Writing positions",
    "write_cue_events": "Writing cue events",
    "write_fences": "Writing fences",
}
PROGRESS_STEPS = 100


def main_import(argv: list[str] | None = None) -> int:
    """Import one site's files into a project file (created if needed)."""
    args = build_import_parser().parse_args(argv)
    console = Console()
    is_new_project = not args.project.exists()
    is_written = False
    try:
        result = import_with_progress(console, args)
        is_written = True
    except FencelensError as error:
        print_plain(console, f"Error: {error}")
        return EXIT_FAILURE
    finally:
        if is_new_project and not is_written:
            args.project.unlink(missing_ok=True)
    lines = render_report(result.report, TextCatalog.load(args.language), result.site)
    print_plain(console, "\n".join(lines))
    return 0


def import_with_progress(console: Console, args: argparse.Namespace) -> ImportResult:
    """Import ``args.files`` as ``args.site`` into ``args.project``, one bar per stage."""
    site = SiteInfo(args.site, validate_time_zone(args.time_zone))
    importer = build_mapped_importer(args.mapping) if args.mapping else None
    request = ImportRequest(expand_patterns(args.files), site, importer)
    columns = (SpinnerColumn(), TextColumn("{task.description}"), BarColumn(), TimeElapsedColumn())
    with Progress(*columns, console=console, transient=True) as bar:
        task = bar.add_task(STAGES["read"], total=PROGRESS_STEPS)

        def show(stage: str, fraction: float) -> None:
            bar.update(task, description=STAGES[stage], completed=fraction * PROGRESS_STEPS)

        result = run_import(request, show)
        with ProjectFile.open(args.project) as project:
            project.add_site(result, show)
    return result


def main_report(argv: list[str] | None = None) -> int:
    """Print the import reports stored in a project file."""
    args = build_report_parser().parse_args(argv)
    console = Console()
    if not args.project.is_file():
        print_plain(console, f"Error: {args.project.name}: no such project file")
        return EXIT_FAILURE
    try:
        with ProjectFile.open(args.project) as project:
            reports = project.load_reports()
    except FencelensError as error:
        print_plain(console, f"Error: {error}")
        return EXIT_FAILURE
    texts = TextCatalog.load(args.language)
    for site, report in reports:
        print_plain(console, "\n".join(render_report(report, texts, site)) + "\n")
    return 0


def expand_patterns(paths: list[Path]) -> list[Path]:
    """Expand ``*`` and ``?`` patterns, which the Windows shells pass on unexpanded."""
    expanded = []
    for path in paths:
        if any(character in path.name for character in "*?"):
            expanded.extend(sorted(path.parent.glob(path.name)) or [path])
        else:
            expanded.append(path)
    return expanded


def print_plain(console: Console, text: str) -> None:
    """Print without rich markup, so names like ``notes [b].csv`` stay intact."""
    console.print(text, markup=False, highlight=False, soft_wrap=True)


def build_import_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="fencelens-import", description=main_import.__doc__)
    parser.add_argument("files", nargs="+", type=Path, help="the export files of one site")
    parser.add_argument(
        "--project", required=True, type=project_path, help=f"project file ({PROJECT_SUFFIX})"
    )
    parser.add_argument("--site", required=True, help="site name, unique within the project")
    parser.add_argument(
        "--mapping", type=Path, help="column mapping (JSON) for CSV files of any other layout"
    )
    parser.add_argument(
        "--time-zone",
        default=DEFAULT_TIME_ZONE,
        help=f"local time zone of the site (default {DEFAULT_TIME_ZONE})",
    )
    add_language_option(parser)
    return parser


def build_report_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="fencelens-report", description=main_report.__doc__)
    parser.add_argument("project", type=Path, help=f"project file ({PROJECT_SUFFIX})")
    add_language_option(parser)
    return parser


def add_language_option(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--language",
        choices=LANGUAGES,
        default=pick_language(locale.getlocale()[0] or ""),
        help="language of the report (default: system language)",
    )


def project_path(text: str) -> Path:
    path = Path(text)
    if path.suffix != PROJECT_SUFFIX:
        raise argparse.ArgumentTypeError(f"project files end in {PROJECT_SUFFIX}")
    return path


def validate_time_zone(name: str) -> str:
    """Return ``name`` if it is an IANA time zone such as Europe/Berlin.

    Raises:
        FencelensError: Otherwise.
    """
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        raise FencelensError(f"unknown time zone {name!r} (expected e.g. Europe/Berlin)") from None
    return name
