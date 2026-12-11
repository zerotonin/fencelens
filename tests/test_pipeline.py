# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_pipeline                                       ║
# ║  « files to report »                                             ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Detect, read, clean and report together.                        ║
# ╚══════════════════════════════════════════════════════════════════╝
"""From files to a checked bundle and report, with a stand-in importer."""

from __future__ import annotations

import pytest

from bundles import FakeImporter, build_bundle, write_fake_files
from fencelens.importers.pipeline import run_import
from fencelens.model.site import SiteInfo

SITE = SiteInfo("Demo", "Europe/Berlin")


def test_run_import_returns_site_with_centre_bundle_and_report(fake_importer, tmp_path):
    result = run_import(write_fake_files(tmp_path), SITE)
    assert result.site.name == "Demo"
    assert result.site.centre is not None
    assert result.report.importer == "fake"
    assert result.report.row_counts["fixes"] == len(result.bundle.fixes)
    assert result.report.created_at.endswith("+00:00")


def test_counts_cue_events_per_kind_after_the_total(fake_importer, tmp_path):
    counts = run_import(write_fake_files(tmp_path), SITE).report.row_counts
    names = list(counts)
    assert names[names.index("cue_events") + 1 : names.index("cue_events") + 4] == [
        "sound",
        "pulse",
        "escape",
    ]
    assert (counts["sound"], counts["pulse"], counts["escape"]) == (2, 1, 1)


def test_progress_reports_read_and_check(fake_importer, tmp_path):
    stages = []
    run_import(write_fake_files(tmp_path), SITE, lambda stage, _fraction: stages.append(stage))
    assert stages == ["read", "check", "check"]


def test_a_malformed_bundle_names_the_importer(monkeypatch, tmp_path):
    class Broken(FakeImporter):
        def read(self, paths):
            bundle = build_bundle()
            return bundle.replace(fixes=bundle.fixes.drop(columns="lat"))

    monkeypatch.setattr("fencelens.importers.IMPORTERS", (Broken(),))
    with pytest.raises(ValueError, match="importer 'fake' returned a malformed bundle"):
        run_import(write_fake_files(tmp_path), SITE)
