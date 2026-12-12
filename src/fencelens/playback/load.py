# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — playback.load                                       ║
# ║  « derive once, play often »                                     ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Open a site for playback; derive first                          ║
# ║  if its measures are missing.                                    ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Open a site for playback, deriving its measures first if they are missing."""

from __future__ import annotations

from fencelens.errors import ProjectFileError
from fencelens.measures.pipeline import run_derive
from fencelens.model.project import ProjectFile
from fencelens.model.report import ImportReport
from fencelens.playback.view import SiteView, StoredResults, build_site_view


def ensure_derived(project: ProjectFile, name: str) -> ImportReport | None:
    """Derive and store the site's measures unless stored; the new report, or None."""
    if not project.load_derived(name, "fence_periods").empty:
        return None
    derived = run_derive(project.load_site_inputs(name))
    project.store_derived(name, derived)
    return derived.report


def load_site_view(project: ProjectFile, name: str) -> SiteView:
    """The site ``name`` ready to play back.

    Raises:
        ProjectFileError: If its measures were not derived yet.
    """
    periods = project.load_derived(name, "fence_periods")
    if periods.empty:
        raise ProjectFileError(f"site {name!r} has no derived measures; derive them first")
    stored = StoredResults(
        periods=periods,
        daily=project.load_derived(name, "daily_measures"),
        episodes=project.load_derived(name, "escape_episodes"),
        animals=project.load_animals(name),
    )
    return build_site_view(project.load_site_inputs(name), stored)
