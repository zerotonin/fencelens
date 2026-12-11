# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — importers.pipeline                                  ║
# ║  « files in, checked bundle out »                                ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Detect, read, clean and report.                                 ║
# ╚══════════════════════════════════════════════════════════════════╝
"""From files to a checked bundle and its report; shared by the CLI and the wizard."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from fencelens.constants import ProgressCallback
from fencelens.importers import detect_importer
from fencelens.importers.cleanup import CleanResult, clean_bundle
from fencelens.model.bundle import BUNDLE_COLUMNS, validate_bundle
from fencelens.model.project import ImportResult, utc_now
from fencelens.model.report import ImportReport
from fencelens.model.site import SiteInfo
from fencelens.model.vocabulary import CueKind


def run_import(
    paths: list[Path], site: SiteInfo, progress: ProgressCallback | None = None
) -> ImportResult:
    """Detect the format, read, check and report; nothing is written yet.

    Progress stages: ``read``, ``check``.

    Raises:
        ImportFormatError: If the files are not recognised or cannot be read.
        ValueError: If the importer returns a malformed bundle (a bug, naming the importer).
    """
    report_progress = progress or (lambda _stage, _fraction: None)
    report_progress("read", 0.0)
    importer = detect_importer(paths)
    bundle = importer.read(paths)
    report_progress("check", 0.0)
    try:
        validate_bundle(bundle)
    except ValueError as error:
        raise ValueError(
            f"importer {importer.name!r} returned a malformed bundle: {error}"
        ) from error
    cleaned = clean_bundle(bundle)
    report = ImportReport(importer.name, utc_now(), count_rows(cleaned), cleaned.findings)
    report_progress("check", 1.0)
    return ImportResult(replace(site, centre=cleaned.centre), cleaned.bundle, report)


def count_rows(cleaned: CleanResult) -> dict[str, int]:
    """Rows per table, and cue events per kind right after the cue-event total."""
    counts = {}
    for name in BUNDLE_COLUMNS:
        counts[name] = len(cleaned.bundle.table(name))
        if name == "cue_events":
            kinds = cleaned.bundle.cue_events["kind"].value_counts()
            counts.update({kind.value: int(kinds.get(kind.value, 0)) for kind in CueKind})
    return counts
