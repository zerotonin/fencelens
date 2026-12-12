# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_dashboard_map                                  ║
# ║  « tiles once, credit always »                                   ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Fence versions, tiles drawn once,                               ║
# ║  attribution and the faded-dot legend.                           ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Herd map: fence versions switch, tiles drawn once, attribution, held dots."""

from __future__ import annotations

import numpy as np
import pytest

from fence_data import at
from fencelens.gui.dashboard.map_view import load_rgba
from fencelens.playback.tiles import Tile
from qt_helpers import make_png


@pytest.fixture
def tile_file(tmp_path):
    path = tmp_path / "tile.png"
    path.write_bytes(make_png())
    return path


def test_map_switches_fence_versions(dashboard, view):
    dashboard.set_step(view.step_of(at(10)))
    north = dashboard.map._border.getData()[0]
    dashboard.set_step(view.step_of(at(60)))
    south = dashboard.map._border.getData()[0]
    assert not np.array_equal(north, south)
    assert len(dashboard.map._fence_items) == 1


def test_tiles_are_drawn_once_and_cleared_with_their_attribution(dashboard, tile_file):
    herd_map = dashboard.map
    tiles = [(Tile(17, 1, 2, (0.0, 10.0, 0.0, 10.0)), tile_file)]
    assert not herd_map._attribution.isVisible()
    herd_map.add_tiles(tiles)
    herd_map.add_tiles(tiles)
    assert herd_map.n_tiles == 1 and herd_map._attribution.isVisible()
    assert "OpenStreetMap" in herd_map._attribution.text
    herd_map.clear_tiles()
    assert herd_map.n_tiles == 0 and not herd_map._attribution.isVisible()


def test_unreadable_cached_tiles_are_skipped(dashboard, tmp_path):
    broken = tmp_path / "1.png"
    broken.write_bytes(b"not a picture")
    assert load_rgba(broken) is None
    dashboard.map.add_tiles([(Tile(17, 1, 2, (0.0, 1.0, 0.0, 1.0)), broken)])
    assert dashboard.map.n_tiles == 0


def test_the_legend_explains_faded_dots(dashboard):
    names = [label.text for _sample, label in dashboard.map._legend.items]
    assert any("min old" in name for name in names)
