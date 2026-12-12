# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — model.vocabulary                                    ║
# ║  « one word per thing »                                          ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Shared words for cues and fence polygons.                       ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Shared words for cues and fences; importers map vendor words onto these."""

from __future__ import annotations

from enum import StrEnum


class CueKind(StrEnum):
    """What the collar did to the animal."""

    SOUND = "sound"
    PULSE = "pulse"
    ESCAPE = "escape"


class FenceKind(StrEnum):
    """Role of a polygon within a fence version."""

    BORDER = "border"
    EXCLUSION = "exclusion"


class FenceStatus(StrEnum):
    """How sure the fence timeline is about the active fence."""

    CLEAR = "clear"
    SWITCHING = "switching"
    UNKNOWN = "unknown"
