# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — cli.common                                          ║
# ║  « plain output, patterns, options »                             ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Shared by every command-line tool.                              ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Helpers shared by the command-line tools: output, paths, options."""

from __future__ import annotations

import argparse
import locale
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from rich.console import Console

from fencelens.constants import LANGUAGES, PROJECT_SUFFIX
from fencelens.errors import FencelensError
from fencelens.i18n import pick_language

EXIT_FAILURE = 2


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
