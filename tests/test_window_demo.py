# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_window_demo                                    ║
# ║  « built once, opened, welcomed once »                           ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Help menu and help link open the demo;                          ║
# ║  the first start shows Getting started;                          ║
# ║  a failed build says why.                                        ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Help → Open demo project, the help link that does the same, and the first start."""

from __future__ import annotations

import re

import pytest
from PySide6.QtCore import QSettings, QUrl

from fencelens.constants import ACTION_SCHEME, LANGUAGES
from fencelens.demo import build_demo_project, layout
from fencelens.gui import demo_opener
from fencelens.gui.dashboard.timeline import ROWS
from fencelens.gui.window import MainWindow
from fencelens.help_catalog import HelpCatalog
from fencelens.i18n import TextCatalog
from qt_helpers import wait_for_jobs

ACTION_LINK = re.compile(rf"\]\({ACTION_SCHEME}:([^)]*)\)")


@pytest.fixture
def demo_path(tmp_path, monkeypatch, answers):
    """Where the demo goes; warning boxes are recorded in ``answers``, never shown."""
    # A fresh machine: the data folder does not exist yet.
    path = tmp_path / "data" / "fencelens" / "demo.fencelens"
    monkeypatch.setattr(demo_opener, "find_demo_path", lambda: path)
    return path


def test_the_first_start_opens_getting_started_and_later_starts_do_not(window, tmp_path):
    window.welcome_once()
    assert window.help_panel.isVisibleTo(window)
    assert window.help_panel.current_link.page == "getting_started"
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    again = MainWindow(TextCatalog.load("en"), HelpCatalog(), settings)
    again.welcome_once()
    assert not again.help_panel.isVisibleTo(again)
    again.close()
    again.deleteLater()


def test_the_menu_builds_the_demo_once_and_opens_it_with_data_everywhere(
    window, demo_path, answers
):
    window._actions["menu.help.demo"].trigger()
    wait_for_jobs(4)
    assert window.project_path == demo_path
    assert window.site_box.currentText() == layout.SITE_NAME
    dashboard = window.dashboard
    assert all(not box.isHidden() for box in dashboard.boxes.values())
    assert [row.key for row in dashboard.timeline.available] == [row.key for row in ROWS]
    built = demo_path.stat().st_mtime_ns
    window.open_demo()
    wait_for_jobs(4)
    assert demo_path.stat().st_mtime_ns == built
    assert answers.warnings == []


@pytest.mark.parametrize("damage", ["html", "truncated"])
def test_a_damaged_demo_is_built_again(window, demo_path, damage):
    demo_path.parent.mkdir(parents=True)
    if damage == "html":
        demo_path.write_text("<html>not a project</html>", encoding="utf-8")
    else:
        build_demo_project(demo_path)
        demo_path.write_bytes(demo_path.read_bytes()[: demo_path.stat().st_size // 2])
    window.open_demo()
    wait_for_jobs(4)
    assert window.project_path == demo_path
    assert window.site_box.currentText() == layout.SITE_NAME


def test_a_second_request_during_the_build_waits_for_the_first(
    window, demo_path, answers, monkeypatch
):
    builds = []

    def count_builds(path, progress=None):
        builds.append(path)
        build_demo_project(path, progress)

    monkeypatch.setattr(demo_opener, "build_demo_project", count_builds)
    window.open_demo()
    window.help_panel._on_anchor_clicked(QUrl(f"{ACTION_SCHEME}:open-demo"))
    wait_for_jobs(4)
    assert answers.warnings == []
    assert window.project_path == demo_path
    assert list(demo_path.parent.iterdir()) == [demo_path]
    assert len(builds) == 1


def test_a_project_opened_during_the_build_stays_open(window, demo_path, tmp_path, answers):
    window.open_demo()
    other = tmp_path / "other.fencelens"
    window.project_path = other  # what opening another project leaves behind
    wait_for_jobs(4)
    assert window.project_path == other
    assert demo_path.exists()


def test_the_link_on_getting_started_opens_the_demo(window, monkeypatch):
    opened = []
    monkeypatch.setitem(window.help_actions, "open-demo", lambda: opened.append(True))
    window.help_panel._on_anchor_clicked(QUrl(f"{ACTION_SCHEME}:open-demo"))
    assert opened == [True]


def test_an_unknown_help_action_is_named_in_the_status_bar(window):
    window.help_panel._on_anchor_clicked(QUrl(f"{ACTION_SCHEME}:fly-to-the-moon"))
    assert "fly-to-the-moon" in window.statusBar().currentMessage()


def test_a_failed_build_says_why(window, demo_path, monkeypatch, answers):

    def fail(path, progress=None):
        raise OSError("disk full")

    monkeypatch.setattr(demo_opener, "build_demo_project", fail)
    window.open_demo()
    wait_for_jobs()
    assert len(answers.warnings) == 1 and "disk full" in answers.warnings[0]
    assert window.project_path is None


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_action_link_in_the_help_is_one_the_window_knows(window, language):
    catalog = HelpCatalog()
    names = [
        name
        for page in catalog.pages(language)
        for name in ACTION_LINK.findall(catalog.read_source(language, page))
    ]
    assert names and set(names) <= set(window.help_actions)
