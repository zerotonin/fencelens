# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — constants                                           ║
# ║  « one source of truth for names and paths »                     ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Languages, resource folders inside the package                  ║
# ║  and the help-link scheme.                                       ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Names, resource paths and language settings shared across fencelens."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Final, TypeAlias

APP_NAME: Final = "fencelens"

# ┌────────────────────────────────────────────────────────────┐
# │ Languages  « every visible text exists in each of these »  │
# └────────────────────────────────────────────────────────────┘

LANGUAGES: Final = ("en", "de")
DEFAULT_LANGUAGE: Final = "en"
SETTINGS_LANGUAGE_KEY: Final = "language"
SETTINGS_WELCOMED_KEY: Final = "help/welcomed"

# Texts below every control key: label, tooltip, What's-this text, help link.
CONTROL_TEXT_FIELDS: Final = ("label", "tip", "more", "help")

# ┌────────────────────────────────────────────────────────────┐
# │ Resources  « shipped inside the package »                  │
# └────────────────────────────────────────────────────────────┘

RESOURCE_DIR: Final = Path(__file__).resolve().parent / "resources"
TEXTS_DIR: Final = RESOURCE_DIR / "texts"
HELP_DIR: Final = RESOURCE_DIR / "help"
# The logo: window, taskbar and desktop-entry icon, README and documentation.
APP_ICON: Final = RESOURCE_DIR / "icons" / "fencelens.svg"

# ┌────────────────────────────────────────────────────────────┐
# │ Help links  « help://page#section »                        │
# └────────────────────────────────────────────────────────────┘

HELP_SCHEME: Final = "help"
HELP_HOME_PAGE: Final = "index"
HELP_HOME_URL: Final = f"{HELP_SCHEME}://{HELP_HOME_PAGE}"
GETTING_STARTED_URL: Final = f"{HELP_SCHEME}://getting_started"
GLOSSARY_PAGE: Final = "glossary"
# Links like ``fencelens:open-demo`` in the help run a command of the window.
ACTION_SCHEME: Final = "fencelens"
OPEN_DEMO_ACTION: Final = "open-demo"

# ┌────────────────────────────────────────────────────────────┐
# │ Project files  « one SQLite file per project »             │
# └────────────────────────────────────────────────────────────┘

PROJECT_SUFFIX: Final = ".fencelens"
SCHEMA_VERSION: Final = 4
DEFAULT_TIME_ZONE: Final = "Europe/Berlin"
# Stored timestamps: ISO 8601, UTC, milliseconds, e.g. 2026-08-12T11:10:28.027+00:00
TIMESTAMP_UNIT: Final = "ms"
UTC_OFFSET_SUFFIX: Final = "+00:00"

# ┌────────────────────────────────────────────────────────────┐
# │ Import checks  « thresholds behind the import report »     │
# └────────────────────────────────────────────────────────────┘

# Smallest detect() confidence that picks an importer without asking.
MIN_DETECT_CONFIDENCE: Final = 0.9
# Fix gaps longer than this are reported (Monil logs every 1 to 20 min).
MAX_FIX_GAP_MINUTES: Final = 60
# Animals with fewer fixes are reported as possibly missing collars.
MIN_FIXES_PER_ANIMAL: Final = 100
# Fixes farther from the site centre are reported (transport, storage).
FAR_FROM_SITE_KM: Final = 5.0
# Examples listed per finding in the import report.
N_REPORT_EXAMPLES: Final = 5
# Valid coordinate ranges in degrees.
MAX_LATITUDE: Final = 90.0
MAX_LONGITUDE: Final = 180.0
# A header with at least this share of a file role's columns counts as that role's
# (detection only; reading needs every column), so a renamed column still points
# to its vendor and gets a precise error.
MIN_COLUMN_SHARE: Final = 0.5
# Rows standing for more cues than this are reported (one cue a second for a minute).
MAX_CUES_PER_ROW: Final = 60
# Smallest closed ring: a triangle plus the repeated first corner.
MIN_RING_POINTS: Final = 4
# Rows written to the project file per batch (bounds memory, paces progress).
WRITE_CHUNK_ROWS: Final = 200_000

# Progress of a long step: stage key and fraction done (0..1).
ProgressCallback: TypeAlias = Callable[[str, float], None]
# Values of one import-report finding or example, by name (see model.report).
ReportValues: TypeAlias = dict[str, str | int | float]

# ┌────────────────────────────────────────────────────────────┐
# │ Geodesy  « mean Earth radius (IUGG) »                      │
# └────────────────────────────────────────────────────────────┘

EARTH_RADIUS_KM: Final = 6371.0088


# ┌────────────────────────────────────────────────────────────┐
# │ Weather and space weather  « fixed names and units »       │
# └────────────────────────────────────────────────────────────┘

# Shared weather variables and their units; every provider converts to these.
WEATHER_UNITS: Final = {
    "air_temp": "°C",
    "rel_humidity": "%",
    "wind_speed": "m/s",
    "shortwave_radiation": "W/m²",
    "precipitation": "mm",
    "pressure": "hPa",
    "sunshine": "min",
}
# Values outside these ranges cannot be true; they are cleared and reported.
# Pressure is at station height (about 540 hPa at 5000 m), not sea level. The
# precipitation bound catches gross errors only; sunshine is bounded by the
# interval itself (series_checks).
WEATHER_LIMITS: Final = {
    "air_temp": (-50.0, 60.0),
    "rel_humidity": (0.0, 100.5),
    "wind_speed": (0.0, 75.0),
    "shortwave_radiation": (-10.0, 1400.0),
    "precipitation": (0.0, 500.0),
    "pressure": (500.0, 1100.0),
}
SPACE_WEATHER_LIMITS: Final = {"hp30": (0.0, 20.0), "ap30": (0.0, 1000.0), "kp": (0.0, 9.0)}
SECONDS_PER_MINUTE: Final = 60
MINUTES_PER_HOUR: Final = 60
METRES_PER_KM: Final = 1000.0
SECONDS_PER_HOUR: Final = 3600
HOURS_PER_DAY: Final = 24
CC_BY_4: Final = "CC BY 4.0"
UNKNOWN_LICENCE: Final = "unknown (see the data provider)"
# A time step longer than this many intervals is a gap.
SERIES_GAP_FACTOR: Final = 2
# A station covering this share of the study period counts as covering it;
# the nearest such station is chosen.
MIN_STATION_COVERAGE: Final = 0.95
# A weather station further away than this is reported.
FAR_STATION_KM: Final = 30.0
# Coordinates sent to an online weather service are rounded to this many degrees.
SENT_COORDINATE_STEP_DEG: Final = 0.1
NET_TIMEOUT_S: Final = 60.0

# ┌────────────────────────────────────────────────────────────┐
# │ Fences and daily measures  « derived, never imported »     │
# └────────────────────────────────────────────────────────────┘

# A collar picks up a new fence at its next sync, so for a while some collars
# still report the old one. Events of the previous fence this soon after the
# new fence's first event belong to the switch, not to a return.
FENCE_SYNC_OVERLAP_HOURS: Final = 2.0
# A switch window or a stretch without a known fence longer than this is
# reported; herds are often quiet overnight, so shorter windows are expected.
FENCE_AMBIGUOUS_HOURS: Final = 12.0
# A fence without any event for longer than this is reported as assumed
# unchanged (collars off, herd moved, or simply no contact with the line).
FENCE_SILENT_DAYS: Final = 3.0
# Positions beyond the fence line by more than this count as an escape
# episode; closer ones are within the error of collar GNSS.
ESCAPE_MIN_DEPTH_M: Final = 10.0
# An escape episode needs this many positions in a row: collars fix every
# 1 to 2 min, so a single position outside is a GNSS jump, not an escape.
ESCAPE_MIN_FIXES: Final = 2
# Steps faster than this (m/s) are GNSS jumps, left out of distance walked;
# cattle walk at about 1 m/s and gallop only briefly.
MAX_ANIMAL_SPEED_M_S: Final = 5.0
# A clear fence period in which fewer than this share of the placed positions
# lie inside is reported: wrong polygon, or the fence no longer in use.
FENCE_CONTRADICTED_INSIDE_SHARE: Final = 0.5
# ...but only periods with at least this many placed positions.
FENCE_CONTRADICTED_MIN_FIXES: Final = 100
# Daily temperature and THI need values in all but this many hours of the day.
WEATHER_MAX_MISSING_HOURS: Final = 4
# Daily coverage: share of the day's bins of this length with a position.
COVERAGE_BIN_MINUTES: Final = 10
# Hp30 at or above this marks a geomagnetic storm that degrades GNSS
# (vendor-copied from DaVaSus gnss_quality).
HP30_STORM_THRESHOLD: Final = 6.0
# Weather variables summed, not averaged, when steps are combined to hours.
WEATHER_SUMMED: Final = ("precipitation", "sunshine")

# ┌────────────────────────────────────────────────────────────┐
# │ Playback and dashboard  « one step, one frame »            │
# └────────────────────────────────────────────────────────────┘

# Wong (2011) colourblind-safe palette; semantic maps live with the views.
WONG: Final = {
    "black": "#000000",
    "orange": "#E69F00",
    "sky_blue": "#56B4E9",
    "bluish_green": "#009E73",
    "yellow": "#F0E442",
    "blue": "#0072B2",
    "vermilion": "#D55E00",
    "reddish_purple": "#CC79A7",
    "grey": "#999999",
}
# Playback advances by this many steps per timer tick (step = fix interval).
PLAY_INTERVAL_MS: Final = 50
PLAY_SPEEDS: Final = (1, 2, 5, 15, 60)
DEFAULT_PLAY_SPEED_INDEX: Final = 1
TRAIL_MINUTES: Final = (0, 10, 30, 60, 180)
# An animal stays on the map at its last position this long (drawn faded).
PLAY_HOLD_MINUTES: Final = 30
DEFAULT_TRAIL_INDEX: Final = 2
# Bin of the timeline plots.
TIMELINE_BIN: Final = "1h"
# Grid of the map's footprint (all positions of the site), metres.
FOOTPRINT_BIN_M: Final = 5.0
MAP_PAD_M: Final = 40.0
# OpenStreetMap background: only after the user agrees; tiles are cached.
TILE_URL: Final = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
TILE_HOST: Final = "tile.openstreetmap.org"
TILE_ZOOM: Final = 17
# Fewer, coarser tiles for large sites: the OSM tile policy forbids bulk downloads.
TILE_MIN_ZOOM: Final = 12
TILE_MAX_COUNT: Final = 64
TILE_ATTRIBUTION: Final = "© OpenStreetMap contributors"
TILE_PAD_M: Final = 300.0
