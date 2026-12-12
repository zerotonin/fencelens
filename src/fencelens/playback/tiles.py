# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — playback.tiles                                      ║
# ║  « a map only when you say so »                                  ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  OpenStreetMap tile maths and a disk cache;                      ║
# ║  downloads only after the user agreed.                           ║
# ╚══════════════════════════════════════════════════════════════════╝
"""OpenStreetMap tiles behind the map: which ones, where they lie, a disk cache.

Vendor-copied from DaVaSus ``vf.dashboard.tiles``. Asking a tile server
for the tiles around a site tells it where the site is, so a download only
happens after the user agreed (the dashboard asks); cached tiles are used
without asking.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from fencelens.constants import (
    TILE_HOST,
    TILE_MAX_COUNT,
    TILE_MIN_ZOOM,
    TILE_PAD_M,
    TILE_URL,
    TILE_ZOOM,
)
from fencelens.errors import FetchError
from fencelens.fences.geometry import LocalProjection
from fencelens.net import fetch_bytes

Extent = tuple[float, float, float, float]
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


@dataclass(frozen=True)
class TileBounds:
    """Geographic edges of one tile in degrees."""

    north: float
    south: float
    west: float
    east: float


@dataclass(frozen=True)
class Tile:
    """One tile and where it lies in the site's local metres."""

    zoom: int
    x: int
    y: int
    extent: Extent


def compute_tile_xy(lat: float, lon: float, zoom: int) -> tuple[int, int]:
    """OSM tile column and row containing (``lat``, ``lon``)."""
    n = 2**zoom
    x = int((lon + 180.0) / 360.0 * n)
    y = int((1.0 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2.0 * n)
    return x, y


def compute_tile_bounds(x: int, y: int, zoom: int) -> TileBounds:
    n = 2**zoom

    def lat_of(row: int) -> float:
        return math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * row / n))))

    return TileBounds(lat_of(y), lat_of(y + 1), x / n * 360.0 - 180.0, (x + 1) / n * 360.0 - 180.0)


def find_covering_tiles(projection: LocalProjection, extent: Extent) -> list[Tile]:
    """Tiles covering ``extent`` (local metres) plus ``TILE_PAD_M``.

    The finest zoom from ``TILE_ZOOM`` down to ``TILE_MIN_ZOOM`` that needs at
    most ``TILE_MAX_COUNT`` tiles; none if even the coarsest needs more.
    """
    x0, x1, y0, y1 = extent
    lat, lon = projection.to_degrees(
        np.array([x0 - TILE_PAD_M, x1 + TILE_PAD_M]), np.array([y0 - TILE_PAD_M, y1 + TILE_PAD_M])
    )
    for zoom in range(TILE_ZOOM, TILE_MIN_ZOOM - 1, -1):
        col0, row0 = compute_tile_xy(lat[1], lon[0], zoom)
        col1, row1 = compute_tile_xy(lat[0], lon[1], zoom)
        if (col1 - col0 + 1) * (row1 - row0 + 1) <= TILE_MAX_COUNT:
            return [
                Tile(zoom, x, y, locate_tile(projection, compute_tile_bounds(x, y, zoom)))
                for x in range(col0, col1 + 1)
                for y in range(row0, row1 + 1)
            ]
    return []


def locate_tile(projection: LocalProjection, bounds: TileBounds) -> Extent:
    """(west, east, south, north) of a tile in local metres."""
    x, y = projection.to_metres(
        np.array([bounds.south, bounds.north]), np.array([bounds.west, bounds.east])
    )
    return float(x[0]), float(x[1]), float(y[0]), float(y[1])


class TileCache:
    """PNG tiles under ``<cache_dir>/<zoom>/<x>/<y>.png``."""

    def __init__(self, cache_dir: Path) -> None:
        self.cache_dir = cache_dir

    def path_for(self, tile: Tile) -> Path:
        return self.cache_dir / str(tile.zoom) / str(tile.x) / f"{tile.y}.png"

    def find_missing(self, tiles: list[Tile]) -> list[Tile]:
        return [tile for tile in tiles if not self.path_for(tile).is_file()]

    def download(self, tile: Tile) -> Path:
        """Fetch one tile into the cache.

        Raises:
            FetchError: If the tile server cannot deliver it or sends something else.
        """
        payload = fetch_bytes(TILE_URL.format(z=tile.zoom, x=tile.x, y=tile.y))
        if not payload.startswith(PNG_SIGNATURE):
            raise FetchError(f"{TILE_HOST} sent something other than a map tile")
        path = self.path_for(tile)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)
        return path
