# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — demo                                                ║
# ║  « a made-up farm to try everything on »                         ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Builds a demo project from synthetic data                       ║
# ║  through the same import, weather and derive                     ║
# ║  code as real files; nothing in it is real.                      ║
# ╚══════════════════════════════════════════════════════════════════╝
"""A demo project with made-up data, built through the same code as real imports.

Nothing here is real: the site, the animals, the weather and the indices
are generated, so the demo can be shared, shown and used in screenshots.
"""

from __future__ import annotations

import hashlib
import uuid
from pathlib import Path

import pandas as pd

from fencelens.constants import ProgressCallback
from fencelens.demo import layout
from fencelens.demo.herd import animal_name, simulate_herd
from fencelens.demo.layout import build_fence_tables
from fencelens.demo.series import build_space_weather, build_weather
from fencelens.importers.pipeline import check_bundle
from fencelens.measures.pipeline import run_derive
from fencelens.model.bundle import ImportBundle, SourceFile, validate_bundle
from fencelens.model.project import ImportResult, ProjectFile
from fencelens.model.series_checks import prepare_space_weather, prepare_weather
from fencelens.model.site import SiteInfo

DEMO_IMPORTER = "demo"
# Raise when the demo data changes, so an old demo file is not reused.
DEMO_VERSION = 1
DEMO_FILE_NAME = f"demo-{DEMO_VERSION}.fencelens"


def build_demo_project(path: Path, progress: ProgressCallback | None = None) -> None:
    """Write the demo project to ``path``, with weather, indices and measures.

    The project is built in a file of its own beside ``path`` and moved
    there when complete, so an interrupted build never leaves a half-made
    demo behind and two builds at once cannot write into each other.

    Progress stages: ``read``, ``write``, ``derive``.
    """
    report_progress = progress or (lambda _stage, _fraction: None)
    report_progress("read", 0.0)
    result = build_demo_import()
    report_progress("write", 0.0)
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(f"{path.name}.{uuid.uuid4().hex}.part")
    try:
        write_demo(partial, result, report_progress)
        partial.replace(path)
    finally:
        partial.unlink(missing_ok=True)
    report_progress("derive", 1.0)


def write_demo(path: Path, result: ImportResult, progress: ProgressCallback) -> None:
    """Store the site, its weather and indices, and derive its measures."""
    with ProjectFile.open(path) as project:
        project.add_site(result)
        period = project.site_period(layout.SITE_NAME)
        project.add_weather(layout.SITE_NAME, prepare_weather(build_weather(), period))
        project.add_space_weather(prepare_space_weather(build_space_weather(), period))
        progress("derive", 0.0)
        derived = run_derive(project.load_site_inputs(layout.SITE_NAME))
        project.store_derived(layout.SITE_NAME, derived)


def build_demo_import() -> ImportResult:
    """The demo site as a checked import, as if read from vendor files."""
    bundle = build_demo_bundle()
    validate_bundle(bundle)
    return check_bundle(bundle, SiteInfo(layout.SITE_NAME, layout.TIME_ZONE), DEMO_IMPORTER)


def build_demo_bundle() -> ImportBundle:
    fixes, events = simulate_herd()
    fences, rings = build_fence_tables()
    names = [animal_name(animal) for animal in range(layout.N_ANIMALS)]
    animals = pd.DataFrame(
        {"animal": names, "collar_id": [f"C-{1001 + n}" for n in range(len(names))]}
    )
    digest = hashlib.sha256(f"fencelens demo {layout.SEED}".encode()).hexdigest()
    return ImportBundle((SourceFile("demo", digest, 0),), animals, fixes, events, fences, rings)
