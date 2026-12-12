# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — cli.desktop                                         ║
# ║  « fencelens-desktop-entry »                                     ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  The taskbar icon on Wayland desktops:                           ║
# ║  desktop entry and logo in the user's                            ║
# ║  data folder, and their removal.                                 ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Install the desktop entry that gives fencelens its icon on Wayland desktops.

GNOME and other Wayland desktops show a window's taskbar icon only from a
desktop entry whose name matches the app's. This command writes that entry
and a copy of the logo to the user's data folder (``$XDG_DATA_HOME``, by
default ``.local/share`` in the home folder); fencelens then also appears in the app menu. Windows,
macOS and X11 take the icon from the running app and need nothing.

Usage:
    fencelens-desktop-entry            write the entry and the icon
    fencelens-desktop-entry --remove   delete them again
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path, PurePath

from rich.console import Console

from fencelens.cli.common import EXIT_FAILURE, print_plain
from fencelens.constants import APP_ICON, APP_NAME
from fencelens.errors import FencelensError

ENTRY_TEMPLATE = """[Desktop Entry]
Type=Application
Name=fencelens
Comment=Import, check and explore virtual-fencing collar data
Comment[de]=Daten virtueller Zäune importieren, prüfen und erkunden
Exec={exec}
Icon={icon}
Terminal=false
Categories=Science;DataVisualization;
StartupWMClass={name}
"""
SYSTEMS_WITHOUT_ENTRY = ("win32", "darwin")
# Characters a quoted Exec argument escapes with a backslash (desktop entry spec).
EXEC_RESERVED = re.compile(r'(["`$\\])')
# String-value escapes of the spec; the backslash comes first.
VALUE_ESCAPES = (("\\", "\\\\"), ("\n", "\\n"), ("\t", "\\t"), ("\r", "\\r"))
REINSTALL_HINT = "install fencelens (pip install -e .) and run fencelens-desktop-entry from there"


@dataclass(frozen=True)
class EntryFiles:
    """Where the desktop entry and its icon go."""

    entry: Path
    icon: Path


def main_desktop_entry(argv: list[str] | None = None) -> int:
    """Write (or with ``--remove`` delete) the desktop entry; prints the files touched."""
    args = build_parser().parse_args(argv)
    console = Console()
    if sys.platform in SYSTEMS_WITHOUT_ENTRY:
        print_plain(console, "Not needed here: this system takes the icon from the running app.")
        return 0
    files = find_entry_files(os.environ)
    try:
        touched = remove_entry(files) if args.remove else write_entry(files, find_launcher())
    except (FencelensError, OSError, UnicodeError) as error:
        print_plain(console, f"Error: {describe_error(error, files)}")
        return EXIT_FAILURE
    verb = "removed" if args.remove else "written"
    for path in touched:
        print_plain(console, f"{verb}: {path}")
    if not touched:
        print_plain(console, "Nothing to remove: no fencelens desktop entry was installed.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="fencelens-desktop-entry",
        description="Install the desktop entry that shows the fencelens icon "
        "in the taskbar of Wayland desktops such as GNOME. Run it again after "
        "reinstalling fencelens in another environment.",
    )
    parser.add_argument("--remove", action="store_true", help="delete the entry and its icon")
    return parser


def describe_error(error: Exception, files: EntryFiles) -> str:
    """A message naming the file and the cause, also for errors that carry neither."""
    if isinstance(error, UnicodeError):
        return f"{files.entry} cannot name a path that is not UTF-8 text ({error})"
    if isinstance(error, OSError):
        return f"{error.filename or files.entry} could not be changed: {error.strerror or error}"
    return str(error)


def find_entry_files(environ: Mapping[str, str]) -> EntryFiles:
    """Entry and icon paths below ``$XDG_DATA_HOME`` (ignored unless absolute)."""
    data_home = Path(environ.get("XDG_DATA_HOME", ""))
    if not data_home.is_absolute():
        data_home = Path.home() / ".local" / "share"
    return EntryFiles(
        entry=data_home / "applications" / f"{APP_NAME}.desktop",
        icon=data_home / "icons" / "hicolor" / "scalable" / "apps" / f"{APP_NAME}.svg",
    )


def find_launcher() -> Path:
    """The ``fencelens`` command: beside this command, beside Python, or on ``PATH``.

    pip puts both commands in one folder, which is not Python's own for a
    ``--user`` install.

    Raises:
        FencelensError: If there is none, or its path has a ``%`` (which an
            Exec line cannot hold reliably).
    """
    beside = [Path(sys.argv[0]).absolute(), Path(sys.executable)]
    found = [path.with_name(APP_NAME) for path in beside] + [shutil.which(APP_NAME)]
    launcher = next((Path(path) for path in found if path and Path(path).is_file()), None)
    if launcher is None:
        raise FencelensError(
            f"no {APP_NAME} command next to {beside[0]}, next to {sys.executable} or on PATH; "
            + REINSTALL_HINT
        )
    if "%" in str(launcher):
        raise FencelensError(
            f"{launcher}: desktop entries cannot start a program whose path contains %; "
            + REINSTALL_HINT.replace("from there", "from a folder without %")
        )
    return launcher


def write_entry(files: EntryFiles, launcher: Path) -> list[Path]:
    """Copy the logo, then write the entry; a failed entry takes the copy away again."""
    for path in (files.entry, files.icon):
        path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(APP_ICON, files.icon)
    text = ENTRY_TEMPLATE.format(
        exec=quote_exec(launcher), icon=escape_value(str(files.icon)), name=APP_NAME
    )
    try:
        files.entry.write_text(text, encoding="utf-8")
    except (OSError, UnicodeError):
        files.icon.unlink(missing_ok=True)
        raise
    return [files.entry, files.icon]


def remove_entry(files: EntryFiles) -> list[Path]:
    """Delete the entry and its icon; returns the ones that were there."""
    removed = [path for path in (files.entry, files.icon) if path.is_file()]
    for path in removed:
        path.unlink()
    return removed


def quote_exec(path: PurePath) -> str:
    """``path`` as one quoted Exec argument, so spaces, quotes and ``$`` survive."""
    return escape_value('"' + EXEC_RESERVED.sub(r"\\\1", str(path)) + '"')


def escape_value(text: str) -> str:
    """Escape a desktop-entry string value."""
    for plain, escaped in VALUE_ESCAPES:
        text = text.replace(plain, escaped)
    return text
