# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — model.site                                          ║
# ║  « where the cows are »                                          ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Name, time zone and centre of a study site.                     ║
# ╚══════════════════════════════════════════════════════════════════╝
"""A study site: its name, local time zone and centre."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SiteInfo:
    """A study site; the centre stays in the project file and is never sent anywhere.

    Attributes:
        name:      Unique within a project.
        time_zone: IANA name such as ``Europe/Berlin``; reports show local times in it.
        centre:    (lat, lon), set by the import from fence borders or fixes.
    """

    name: str
    time_zone: str
    centre: tuple[float, float] | None = None
