# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_dashboard_transport                            ║
# ║  « the clock says where it ticks »                               ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Transport bar: local clock and                                  ║
# ║  a tip on every button.                                          ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Transport bar: the clock in local time, a tip on every button."""

from __future__ import annotations

from PySide6.QtCore import QDateTime
from PySide6.QtWidgets import QWidgetAction

from fencelens.gui.dashboard.dashboard import to_qt


def test_clock_shows_the_sites_local_time(dashboard, view):
    dashboard.set_step(0)
    shown = dashboard.transport.clock.dateTime()
    assert shown.toMSecsSinceEpoch() == QDateTime(to_qt(view.steps[0])).toMSecsSinceEpoch()
    assert "02:00" in dashboard.transport.clock.text()


def test_no_toolbar_button_without_texts(dashboard):
    buttons = [
        action
        for action in dashboard.transport.actions()
        if not action.isSeparator() and not isinstance(action, QWidgetAction)
    ]
    assert len(buttons) == len(dashboard.transport.actions_by_key)
    for action in buttons:
        assert action.toolTip(), action.text()
