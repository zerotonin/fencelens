# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_cli_desktop                                    ║
# ║  « the icon where GNOME looks for it »                           ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Entry and icon written, quoted, removed;                        ║
# ║  errors that name the cause.                                     ║
# ╚══════════════════════════════════════════════════════════════════╝
"""fencelens-desktop-entry: files written where Wayland desktops look, and removed."""

from __future__ import annotations

import os
import sys
from pathlib import Path, PurePosixPath

import pytest

from fencelens.cli import desktop
from fencelens.cli.common import EXIT_FAILURE
from fencelens.cli.desktop import find_entry_files, main_desktop_entry, quote_exec
from fencelens.constants import APP_ICON


@pytest.fixture
def data_home(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    monkeypatch.setattr(desktop.sys, "platform", "linux")
    launcher = tmp_path / "env bin" / "fencelens"
    launcher.parent.mkdir()
    launcher.write_text("", encoding="utf-8")
    monkeypatch.setattr(desktop.sys, "executable", str(launcher.with_name("python")))
    monkeypatch.setattr(desktop.sys, "argv", [str(tmp_path / "elsewhere" / "pytest")])
    monkeypatch.setattr(desktop.shutil, "which", lambda name: None)
    return tmp_path / "share"


def read_entry(path: Path) -> dict[str, str]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return dict(line.split("=", 1) for line in lines if "=" in line)


def test_the_entry_starts_fencelens_with_its_logo(data_home, capsys):
    assert main_desktop_entry([]) == 0
    files = find_entry_files({"XDG_DATA_HOME": str(data_home)})
    entry = read_entry(files.entry)
    assert files.entry == data_home / "applications" / "fencelens.desktop"
    launcher = Path(desktop.sys.executable).with_name("fencelens")
    assert entry["Exec"] == quote_exec(launcher)
    assert Path(entry["Icon"]) == files.icon
    assert files.icon.read_bytes() == APP_ICON.read_bytes()
    assert entry["StartupWMClass"] == "fencelens"
    assert "written" in capsys.readouterr().out


def test_remove_deletes_both_files_and_says_when_there_is_nothing(data_home, capsys):
    main_desktop_entry([])
    files = find_entry_files({"XDG_DATA_HOME": str(data_home)})
    assert main_desktop_entry(["--remove"]) == 0
    assert not files.entry.exists() and not files.icon.exists()
    assert main_desktop_entry(["--remove"]) == 0
    assert "Nothing to remove" in capsys.readouterr().out


def test_a_relative_data_home_falls_back_to_the_home_folder():
    files = find_entry_files({"XDG_DATA_HOME": "relative/share"})
    assert files.entry == Path.home() / ".local" / "share" / "applications" / "fencelens.desktop"


def test_spaces_quotes_dollars_and_backslashes_survive_the_quoting():
    assert quote_exec(PurePosixPath('/opt/a b/$x"')) == '"/opt/a b/\\\\$x\\\\""'
    # The spec writes one backslash inside a quoted argument as four.
    assert quote_exec(PurePosixPath("/opt/a\\b")) == '"/opt/a\\\\\\\\b"'
    assert quote_exec(PurePosixPath("/opt/a\nb")) == '"/opt/a\\nb"'


def test_a_user_install_finds_the_command_beside_this_one(data_home, monkeypatch, tmp_path):
    user_bin = tmp_path / "user bin"
    user_bin.mkdir()
    (user_bin / "fencelens").write_text("", encoding="utf-8")
    monkeypatch.setattr(desktop.sys, "argv", [str(user_bin / "fencelens-desktop-entry")])
    monkeypatch.setattr(desktop.sys, "executable", str(tmp_path / "system" / "python3"))
    assert desktop.find_launcher() == user_bin / "fencelens"


def test_a_percent_in_the_path_is_refused_with_the_reason(data_home, monkeypatch, tmp_path, capsys):
    odd = tmp_path / "100%" / "fencelens"
    odd.parent.mkdir()
    odd.write_text("", encoding="utf-8")
    monkeypatch.setattr(desktop.sys, "argv", [str(odd.with_name("fencelens-desktop-entry"))])
    assert main_desktop_entry([]) == EXIT_FAILURE
    assert "contains %" in capsys.readouterr().out
    assert not (data_home / "applications").exists()


def test_without_a_launcher_the_message_says_how_to_install(data_home, monkeypatch, capsys):
    monkeypatch.setattr(desktop.sys, "executable", str(data_home / "nowhere" / "python"))
    assert main_desktop_entry([]) == EXIT_FAILURE
    assert "pip install -e ." in capsys.readouterr().out


@pytest.mark.skipif(
    sys.platform == "win32" or os.geteuid() == 0, reason="POSIX permissions, not root"
)
def test_a_folder_that_cannot_be_written_is_named(data_home, capsys):
    data_home.mkdir()
    data_home.chmod(0o500)
    try:
        assert main_desktop_entry([]) == EXIT_FAILURE
    finally:
        data_home.chmod(0o700)
    out = capsys.readouterr().out
    assert "could not be changed" in out and "applications" in out


@pytest.mark.parametrize("system", ["win32", "darwin"])
def test_windows_and_macos_need_no_entry(data_home, monkeypatch, capsys, system):
    monkeypatch.setattr(desktop.sys, "platform", system)
    assert main_desktop_entry([]) == 0
    assert not (data_home / "applications").exists()
    assert "Not needed" in capsys.readouterr().out


def test_a_failed_entry_leaves_no_icon_behind(data_home, capsys):
    files = find_entry_files({"XDG_DATA_HOME": str(data_home)})
    files.entry.mkdir(parents=True)  # a folder where the entry file should go
    assert main_desktop_entry([]) == EXIT_FAILURE
    assert not files.icon.exists()
    assert "fencelens.desktop could not be changed" in capsys.readouterr().out


def test_an_error_without_a_file_name_still_names_the_entry(tmp_path):
    files = find_entry_files({"XDG_DATA_HOME": str(tmp_path)})
    message = desktop.describe_error(OSError("disk full"), files)
    assert str(files.entry) in message and "disk full" in message
