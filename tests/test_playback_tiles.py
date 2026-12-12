# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_playback_tiles                                 ║
# ║  « no tile without a reason »                                    ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Tile maths, zoom limit and cache;                               ║
# ║  downloads are faked.                                            ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Tile maths, covering tiles and the cache; downloads are faked."""

from __future__ import annotations

import pytest

from fencelens.constants import TILE_MAX_COUNT, TILE_ZOOM
from fencelens.fences.geometry import LocalProjection
from fencelens.playback import tiles
from fencelens.playback.tiles import (
    PNG_SIGNATURE,
    Tile,
    TileCache,
    compute_tile_bounds,
    compute_tile_xy,
    find_covering_tiles,
)

PROJECTION = LocalProjection(50.0, 10.0)


def test_tile_xy_and_bounds_agree():
    assert compute_tile_xy(0.0, 0.0, 1) == (1, 1)
    x, y = compute_tile_xy(50.0, 10.0, TILE_ZOOM)
    bounds = compute_tile_bounds(x, y, TILE_ZOOM)
    assert bounds.south <= 50.0 <= bounds.north and bounds.west <= 10.0 <= bounds.east


def test_covering_tiles_cover_the_extent_and_lie_where_they_belong():
    covering = find_covering_tiles(PROJECTION, (-100.0, 100.0, -100.0, 100.0))
    west = min(tile.extent[0] for tile in covering)
    east = max(tile.extent[1] for tile in covering)
    south = min(tile.extent[2] for tile in covering)
    north = max(tile.extent[3] for tile in covering)
    assert west <= -400 and east >= 400 and south <= -400 and north >= 400
    first = covering[0]
    assert first.extent[0] < first.extent[1] and first.extent[2] < first.extent[3]
    assert first.zoom == TILE_ZOOM


def test_large_sites_get_coarser_tiles_never_more_than_the_limit():
    covering = find_covering_tiles(PROJECTION, (-3000.0, 3000.0, -3000.0, 3000.0))
    assert 0 < len(covering) <= TILE_MAX_COUNT and covering[0].zoom < TILE_ZOOM
    assert find_covering_tiles(PROJECTION, (-1e6, 1e6, -1e6, 1e6)) == []


def test_cache_downloads_only_missing_tiles(tmp_path, monkeypatch):
    fetched = []
    payload = PNG_SIGNATURE + b"rest"
    monkeypatch.setattr(tiles, "fetch_bytes", lambda url: fetched.append(url) or payload)
    cache = TileCache(tmp_path)
    tile = Tile(TILE_ZOOM, 5, 7, (0.0, 1.0, 0.0, 1.0))
    assert cache.find_missing([tile]) == [tile]
    path = cache.download(tile)
    assert path.read_bytes() == payload and path == tmp_path / str(TILE_ZOOM) / "5" / "7.png"
    assert cache.find_missing([tile]) == []
    assert fetched == [f"https://tile.openstreetmap.org/{TILE_ZOOM}/5/7.png"]


def test_download_errors_name_the_host(tmp_path, monkeypatch):
    from fencelens.errors import FetchError

    def refuse(url):
        raise FetchError("tile.openstreetmap.org answered 403")

    monkeypatch.setattr(tiles, "fetch_bytes", refuse)
    with pytest.raises(FetchError, match="tile.openstreetmap.org"):
        TileCache(tmp_path).download(Tile(TILE_ZOOM, 1, 1, (0.0, 1.0, 0.0, 1.0)))
    assert not any(tmp_path.rglob("*.png"))


def test_a_page_instead_of_a_tile_is_refused_and_not_cached(tmp_path, monkeypatch):
    from fencelens.errors import FetchError

    monkeypatch.setattr(tiles, "fetch_bytes", lambda _url: b"<html>blocked</html>")
    with pytest.raises(FetchError, match="other than a map tile"):
        TileCache(tmp_path).download(Tile(TILE_ZOOM, 1, 1, (0.0, 1.0, 0.0, 1.0)))
    assert not any(tmp_path.rglob("*.png"))
