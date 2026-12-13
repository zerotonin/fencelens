# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — importers.pipeline                                  ║
# ║  « files in, checked bundle out »                                ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Detect, read, clean and report.                                 ║
# ╚══════════════════════════════════════════════════════════════════╝
"""From files to a checked bundle and its report; shared by the CLI and the wizard."""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

from fencelens.constants import ProgressCallback
from fencelens.errors import ImportFormatError
from fencelens.importers import detect_importer
from fencelens.importers.base import Importer
from fencelens.importers.cleanup import CleanResult, clean_bundle
from fencelens.model.bundle import BUNDLE_COLUMNS, ImportBundle, validate_bundle
from fencelens.model.project import ImportResult
from fencelens.model.report import ImportReport, utc_now
from fencelens.model.site import SiteInfo
from fencelens.model.vocabulary import CueKind
from fencelens.parsing import validate_paths


@dataclass(frozen=True)
class ImportRequest:
    """What to import as which site; ``importer`` None means detect it from the files."""

    paths: list[Path]
    site: SiteInfo
    importer: Importer | None = None


def run_import(request: ImportRequest, progress: ProgressCallback | None = None) -> ImportResult:
    """Detect the format (unless given), read, check and report; nothing is written yet.

    Progress stages: ``read``, ``check``.

    Raises:
        ImportFormatError: If the files are not recognised, cannot be read or hold no positions.
        ValueError: If the importer returns a malformed bundle (a bug, naming the importer).
    """
    report_progress = progress or (lambda _stage, _fraction: None)
    report_progress("read", 0.0)
    validate_paths(request.paths)
    importer = request.importer or detect_importer(request.paths)
    bundle = importer.read(request.paths)
    if bundle.fixes.empty:
        names = ", ".join(path.name for path in request.paths)
        raise ImportFormatError(names, "the files hold no positions (only a header?)")
    report_progress("check", 0.0)
    try:
        validate_bundle(bundle)
    except ValueError as error:
        raise ValueError(
            f"importer {importer.name!r} returned a malformed bundle: {error}"
        ) from error
    result = check_bundle(bundle, request.site, importer.name)
    report_progress("check", 1.0)
    return result


def check_bundle(bundle: ImportBundle, site: SiteInfo, importer_name: str) -> ImportResult:
    """Clean a valid bundle and report on it, as for files read by ``importer_name``."""
    cleaned = clean_bundle(bundle)
    report = ImportReport(importer_name, utc_now(), count_rows(cleaned), cleaned.findings)
    return ImportResult(replace(site, centre=cleaned.centre), cleaned.bundle, report)


def count_rows(cleaned: CleanResult) -> dict[str, int]:
    """Rows per table, and the number of cues per kind right after the cue-event rows."""
    counts = {}
    for name in BUNDLE_COLUMNS:
        counts[name] = len(cleaned.bundle.table(name))
        if name == "cue_events":
            kinds = cleaned.bundle.cue_events.groupby("kind")["n_cues"].sum()
            counts.update({kind.value: int(kinds.get(kind.value, 0)) for kind in CueKind})
    return counts
