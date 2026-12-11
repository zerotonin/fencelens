# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_report                                         ║
# ║  « same report, two languages »                                  ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  JSON storage and rendering.                                     ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Import reports: storage as JSON and rendering in both languages."""

from __future__ import annotations

from fencelens.i18n import TextCatalog
from fencelens.model.report import Finding, ImportReport, render_report
from fencelens.model.site import SiteInfo

SITE = SiteInfo("Demo", "Europe/Berlin")
REPORT = ImportReport(
    importer="fake",
    created_at="2026-06-01T10:00:00.000+00:00",
    row_counts={"fixes": 12, "cue_events": 3, "pulse": 1},
    findings=(
        Finding("duplicate_fixes", 1, is_removal=True),
        Finding(
            "fix_gaps",
            2,
            (
                {
                    "animal": "000123",
                    "start_at": "2026-06-01T08:00:00.000+00:00",
                    "end_at": "2026-06-01T09:30:00.000+00:00",
                    "hours": 1.5,
                },
            ),
            {"minutes": 60},
        ),
        Finding("fixes_far_from_site", 4, params={"km": 5.0}),
    ),
)


def test_report_survives_a_json_round_trip():
    assert ImportReport.from_json(REPORT.to_json()) == REPORT


def test_render_shows_local_times_and_names_the_zone():
    lines = render_report(REPORT, TextCatalog.load("en"), SITE)
    assert lines[0] == "Import report: Demo (fake, 2026-06-01 12:00, times in Europe/Berlin)"
    assert "    000123: 2026-06-01 10:00 to 2026-06-01 11:30 (1.5 h)" in lines


def test_render_lists_counts_per_table_and_cue_kind():
    lines = render_report(REPORT, TextCatalog.load("en"), SITE)
    assert "  Positions: 12" in lines
    assert "      of which pulses: 1" in lines
    assert any(line.startswith("  removed:") and line.endswith(": 1") for line in lines)


def test_render_in_german_uses_german_dates_and_decimal_commas():
    lines = render_report(REPORT, TextCatalog.load("de"), SITE)
    assert lines[0].startswith("Importbericht: Demo (fake, 01.06.2026 12:00")
    assert "    000123: 01.06.2026 10:00 bis 01.06.2026 11:30 (1,5 h)" in lines
    assert any("mehr als 5 km" in line for line in lines)


def test_render_says_when_there_is_nothing_to_report():
    empty = ImportReport("fake", REPORT.created_at, {}, ())
    assert render_report(empty, TextCatalog.load("en"), SITE)[-1] == "  Nothing to report."
