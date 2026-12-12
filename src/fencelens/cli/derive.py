# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — cli.derive                                          ║
# ║  « fencelens-derive »                                            ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Derive measures per site, store them, print                     ║
# ║  the report and export CSV files.                                ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Derive the fence timeline, escape episodes and daily measures; export them as CSV.

Usage:
    fencelens-derive --project study.fencelens
    fencelens-derive --project study.fencelens --site Hilltop --csv results
"""

from __future__ import annotations

import argparse
import re
from dataclasses import dataclass
from pathlib import Path

from rich.console import Console

from fencelens.cli.common import EXIT_FAILURE, add_language_option, print_plain, project_path
from fencelens.constants import PROJECT_SUFFIX
from fencelens.errors import FencelensError
from fencelens.i18n import TextCatalog
from fencelens.measures.pipeline import run_derive
from fencelens.model.project import ProjectFile
from fencelens.model.report import render_report

# Derived table → file name ending of its CSV export.
EXPORTS = {
    "fence_periods": "fence_periods",
    "daily_measures": "daily",
    "escape_episodes": "escape_episodes",
}


@dataclass(frozen=True)
class DeriveRun:
    """What every site of one ``fencelens-derive`` call shares."""

    console: Console
    project: ProjectFile
    texts: TextCatalog
    csv: Path | None
    stems: dict[str, str]


def main_derive(argv: list[str] | None = None) -> int:
    """Derive measures for every site (or the named ones), store them and print the reports.

    A site that fails is reported and skipped; the others are still derived.
    """
    args = build_parser().parse_args(argv)
    console = Console()
    if not args.project.is_file():
        print_plain(console, f"Error: {args.project.name}: no such project file")
        return EXIT_FAILURE
    try:
        if args.csv:
            prepare_folder(args.csv)
        with ProjectFile.open(args.project) as project:
            texts = TextCatalog.load(args.language)
            run = DeriveRun(
                console, project, texts, args.csv, build_csv_stems(project.site_names())
            )
            failed = [
                name for name in args.site or project.site_names() if not derive_site(run, name)
            ]
    except FencelensError as error:
        print_plain(console, f"Error: {error}")
        return EXIT_FAILURE
    return EXIT_FAILURE if failed else 0


def derive_site(run: DeriveRun, name: str) -> bool:
    """Derive, store, report and export one site; False (with a message) if it failed."""
    try:
        with run.console.status(f"Deriving measures for {name}"):
            derived = run_derive(run.project.load_site_inputs(name))
            run.project.store_derived(name, derived)
        lines = render_report(derived.report, run.texts, run.project.site_info(name))
        print_plain(run.console, "\n".join(lines) + "\n")
        if run.csv:
            for path in export_site(run.project, name, run.csv / run.stems[name]):
                print_plain(run.console, f"Wrote {path}")
    except FencelensError as error:
        print_plain(run.console, f"Error: {name}: {error}")
        return False
    return True


def prepare_folder(folder: Path) -> None:
    """Create the CSV folder before any work, so a bad ``--csv`` fails first."""
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise FencelensError(f"cannot use {folder} as the CSV folder ({error.strerror})") from error


def build_csv_stems(names: list[str]) -> dict[str, str]:
    """A file-name stem per site, unique ignoring case (Windows and macOS ignore it).

    Sites whose names give the same stem get their position in the sorted
    list appended, so each run writes the same files.
    """
    stems = {name: re.sub(r"[^\w-]+", "_", name).strip("_") or "site" for name in names}
    counts: dict[str, int] = {}
    for stem in stems.values():
        counts[stem.casefold()] = counts.get(stem.casefold(), 0) + 1
    return {
        name: stem if counts[stem.casefold()] == 1 else f"{stem}_{k + 1}"
        for k, (name, stem) in enumerate(sorted(stems.items()))
    }


def export_site(project: ProjectFile, name: str, stem: Path) -> list[Path]:
    """Write the derived tables of the site ``name`` as UTF-8 CSV files; times in UTC.

    Raises:
        FencelensError: If a file cannot be written.
    """
    written = []
    for table, ending in EXPORTS.items():
        frame = project.load_derived(name, table)
        if "candidates" in frame:
            frame["candidates"] = frame["candidates"].map("; ".join)
        path = stem.with_name(f"{stem.name}_{ending}.csv")
        try:
            frame.to_csv(path, index=False, encoding="utf-8")
        except OSError as error:
            raise FencelensError(f"cannot write {path} ({error.strerror})") from error
        written.append(path)
    return written


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="fencelens-derive", description=main_derive.__doc__)
    parser.add_argument(
        "--project", required=True, type=project_path, help=f"project file ({PROJECT_SUFFIX})"
    )
    parser.add_argument(
        "--site", action="append", help="site to derive (repeat for several; default: all)"
    )
    parser.add_argument("--csv", type=Path, help="folder for CSV exports of the derived tables")
    add_language_option(parser)
    return parser
