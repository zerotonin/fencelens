# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — gui.site_session                                    ║
# ║  « one project, many sites »                                     ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Loads sites in the background, newest request                   ║
# ║  wins; map tiles only for allowed sites.                         ║
# ╚══════════════════════════════════════════════════════════════════╝
"""The open project: its sites, loading one for playback, the map background.

Each load opens the project file on the worker thread (a SQLite connection
belongs to the thread that opened it) and closes it again; the dashboard
keeps only the loaded view. One load runs at a time; a request made
meanwhile replaces any waiting one and starts when the running one ends,
whose result is then dropped.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QObject, QSettings, QStandardPaths, Signal

from fencelens.constants import ProgressCallback
from fencelens.errors import FencelensError, ProjectFileError
from fencelens.gui.worker import Handlers, start_task
from fencelens.model.project import ProjectFile
from fencelens.playback.load import ensure_derived, load_site_view
from fencelens.playback.tiles import Tile, TileCache, find_covering_tiles
from fencelens.playback.view import SiteView

SETTINGS_BACKGROUND_KEY = "map/background"
SETTINGS_SITES_KEY = "map/allowed_sites"
TILE_CACHE_DIR = "tiles"


@dataclass(frozen=True)
class SiteRequest:
    """Which site of which project to load, and whether to derive it first."""

    project: Path
    site: str
    derive: bool


@dataclass(frozen=True)
class TileBatch:
    """Tiles ready to draw for one loaded view."""

    view: SiteView
    tiles: list[tuple[Tile, Path]]


def read_sites(path: Path) -> dict[str, bool]:
    """Site names of a project and whether their measures are derived.

    Raises:
        ProjectFileError: If ``path`` is not an existing project file (nothing is created).
    """
    if not path.is_file():
        raise ProjectFileError(f"{path.name}: no such project file")
    with ProjectFile.open(path) as project:
        return {
            name: not project.load_derived(name, "fence_periods").empty
            for name in project.site_names()
        }


def load_site(request: SiteRequest, progress: ProgressCallback) -> tuple[SiteRequest, SiteView]:
    """Derive the site's measures if asked, then load it for playback."""
    if not request.project.is_file():
        raise ProjectFileError(f"{request.project.name}: no such project file")
    with ProjectFile.open(request.project) as project:
        if request.derive:
            progress("derive", 0.0)
            ensure_derived(project, request.site)
        progress("load", 0.0)
        return request, load_site_view(project, request.site)


def site_key(project: Path, site: str) -> str:
    """A stable key for one site of one project, without its name or path in clear."""
    return hashlib.sha256(f"{project.resolve()}\n{site}".encode()).hexdigest()[:16]


class SiteSession(QObject):
    """Loads sites in the background; reports the view, an error or progress."""

    loaded = Signal(object, object)
    failed = Signal(str)
    progress = Signal(str, float)
    tiles_ready = Signal(object)
    tiles_failed = Signal(int, int, str)

    def __init__(self, settings: QSettings, parent: QObject) -> None:
        super().__init__(parent)
        self.settings = settings
        self.is_busy = False
        self._waiting: SiteRequest | None = None
        # Read by the download thread; QSettings objects are not shared across threads.
        self._may_download = self.is_background_on

    def load(self, request: SiteRequest) -> None:
        """Load ``request`` now, or as soon as the running load ends."""
        if self.is_busy:
            self._waiting = request
            return
        self.is_busy = True
        handlers = Handlers(self._on_loaded, self._on_failed, self.progress.emit)
        start_task(lambda progress: load_site(request, progress), handlers, self)

    @property
    def is_background_on(self) -> bool:
        return str(self.settings.value(SETTINGS_BACKGROUND_KEY, "false")) == "true"

    def set_background(self, is_on: bool) -> None:
        self.settings.setValue(SETTINGS_BACKGROUND_KEY, "true" if is_on else "false")
        self._may_download = is_on

    def is_site_allowed(self, project: Path, site: str) -> bool:
        return site_key(project, site) in self._allowed_sites()

    def allow_site(self, project: Path, site: str) -> None:
        self.settings.setValue(
            SETTINGS_SITES_KEY, [*self._allowed_sites(), site_key(project, site)]
        )

    def download_tiles(self, view: SiteView, missing: list[Tile]) -> None:
        """Fetch ``missing`` tiles; failures are counted, not fatal."""
        cache = TileCache(tile_cache_dir())

        def job(_progress: ProgressCallback) -> tuple[TileBatch, int, str]:
            fetched, errors = [], []
            for tile in missing:
                if not self._may_download:
                    break
                try:
                    fetched.append((tile, cache.download(tile)))
                except (FencelensError, OSError) as error:
                    errors.append(str(error))
            return TileBatch(view, fetched), len(errors), errors[0] if errors else ""

        def on_failed(message: str) -> None:
            self.tiles_failed.emit(len(missing), len(missing), message)

        start_task(job, Handlers(self._on_tiles, on_failed), self)

    def _on_tiles(self, result: tuple[TileBatch, int, str]) -> None:
        batch, n_failed, reason = result
        self.tiles_ready.emit(batch)
        if n_failed:
            self.tiles_failed.emit(n_failed, n_failed + len(batch.tiles), reason)

    def _allowed_sites(self) -> list[str]:
        value = self.settings.value(SETTINGS_SITES_KEY, [])
        return [value] if isinstance(value, str) else list(value or [])

    def _on_loaded(self, result: tuple[SiteRequest, SiteView]) -> None:
        self.is_busy = False
        if self._start_waiting():
            return
        self.loaded.emit(*result)

    def _on_failed(self, message: str) -> None:
        self.is_busy = False
        if self._start_waiting():
            return
        self.failed.emit(message)

    def _start_waiting(self) -> bool:
        """Start the waiting request, if any; the finished result is then out of date."""
        request, self._waiting = self._waiting, None
        if request is None:
            return False
        self.load(request)
        return True


def plan_tiles(
    view: SiteView, extent: tuple[float, ...]
) -> tuple[list[tuple[Tile, Path]], list[Tile]]:
    """(cached tiles with their files, tiles still to download) for ``view``."""
    cache = TileCache(tile_cache_dir())
    tiles = find_covering_tiles(view.projection, extent)
    missing = cache.find_missing(tiles)
    cached = [(tile, cache.path_for(tile)) for tile in tiles if tile not in missing]
    return cached, missing


def tile_cache_dir() -> Path:
    base = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.CacheLocation)
    return Path(base) / TILE_CACHE_DIR
