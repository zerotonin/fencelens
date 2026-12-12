# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — gui.dashboard.style                                 ║
# ║  « Wong colours with meaning »                                   ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Semantic colours and sizes of the dashboard.                    ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Semantic colours and sizes of the dashboard (Wong 2011 palette)."""

from __future__ import annotations

from fencelens.constants import WONG
from fencelens.fences.geometry import Place
from fencelens.model.vocabulary import CueKind
from fencelens.playback.view import NO_FIX

PLACE_COLOURS = {
    Place.INSIDE: WONG["bluish_green"],
    Place.OUTSIDE: WONG["vermilion"],
    Place.EXCLUDED: WONG["reddish_purple"],
    Place.NO_FENCE: WONG["grey"],
    NO_FIX: WONG["grey"],
}
CUE_COLOURS = {
    CueKind.SOUND: WONG["orange"],
    CueKind.PULSE: WONG["vermilion"],
    CueKind.ESCAPE: WONG["reddish_purple"],
}
SERIES_COLOURS = {
    "air_temp": WONG["vermilion"],
    "thi": WONG["orange"],
    "precipitation": WONG["blue"],
    "hp30": WONG["reddish_purple"],
    "position_share": WONG["bluish_green"],
    # The colour of a position outside on the map.
    "share_outside": WONG["vermilion"],
    "distance_m": WONG["blue"],
}
BORDER_COLOUR = WONG["blue"]
# Same colour as a position inside an exclusion zone.
EXCLUSION_COLOUR = WONG["reddish_purple"]
FOOTPRINT_COLOUR = WONG["grey"]
TRAIL_COLOUR = WONG["sky_blue"]
SELECTED_COLOUR = WONG["orange"]
CENTROID_COLOUR = WONG["black"]
CURSOR_COLOUR = WONG["black"]
INK_COLOUR = WONG["black"]
BACKGROUND_COLOUR = "#FFFFFF"
# Legend and attribution boxes: white, slightly see-through (hex + alpha).
LEGEND_BACKGROUND = "#FFFFFFC8"
# Shading of the timeline (hex colour + alpha).
UNCERTAIN_SHADE = WONG["yellow"] + "60"
STORM_SHADE = WONG["reddish_purple"] + "40"
SILENT_SHADE = WONG["grey"] + "50"

DOT_SIZE = 11
RING_SIZE = 22
CENTROID_SIZE = 16
SCALE_BAR_M = 50.0
FOOTPRINT_ALPHA = 70
EXCLUSION_ALPHA = 60
# A position held from an earlier step is drawn faded.
HELD_ALPHA = 110
BORDER_WIDTH = 2.5
TRAIL_WIDTH = 1.2
# Qt draws 1 px lines on a fast path; 1.2 px doubled the timeline's paint time.
SERIES_WIDTH = 1.0
CURSOR_WIDTH = 2
DOT_EDGE_WIDTH = 0.8
RING_WIDTH = 3
CENTROID_WIDTH = 2
LABEL_Z = 20
FENCE_Z = -4.0
FOOTPRINT_Z = -5.0
TILE_Z = -10.0
SHADE_Z = -10.0
