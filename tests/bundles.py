# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — bundles                                             ║
# ║  « a small farm in code »                                        ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Vendor-neutral bundles for clean-up and storage.                ║
# ╚══════════════════════════════════════════════════════════════════╝
"""A small vendor-neutral bundle with one case of everything clean-up looks for.

Animal ``a``: fixes at 0, 10, 20 (twice), 30 (0°/0°) and 200 min, so one
gap of 180 min. Animal ``b`` starts at 300 min, 100 min after ``a`` ends,
so an ungrouped gap check would find a second gap; its last fix is far
away. Animal ``c`` only has a cue event.
"""

from __future__ import annotations

import pandas as pd

from fencelens.model.bundle import ImportBundle, SourceFile

START = pd.Timestamp("2026-06-01T08:00:00Z")
FILES = (
    SourceFile("positions.csv", "1" * 64, 100),
    SourceFile("events.csv", "2" * 64, 100),
    SourceFile("fences.csv", "3" * 64, 100),
)
NAN = float("nan")


def at(minutes: float) -> pd.Timestamp:
    return START + pd.Timedelta(minutes=minutes)


def square(lon: float, lat: float, half: float) -> tuple[tuple[float, float], ...]:
    corners = [
        (lon - half, lat - half),
        (lon + half, lat - half),
        (lon + half, lat + half),
        (lon - half, lat + half),
    ]
    return (*corners, corners[0])


def build_bundle() -> ImportBundle:
    fixes = pd.DataFrame(
        [
            ("a", at(0), 50.0, 10.0),
            ("a", at(10), 50.001, 10.001),
            ("a", at(20), 50.002, 10.0),
            ("a", at(20), 50.002, 10.0),
            ("a", at(30), 0.0, 0.0),
            ("a", at(200), 50.0, 10.002),
            ("b", at(300), 50.0, 10.0),
            ("b", at(310), 50.001, 10.0),
            ("b", at(320), 51.0, 10.0),
        ],
        columns=["animal", "time", "lat", "lon"],
    ).assign(source="positions.csv")
    events = pd.DataFrame(
        [
            ("a", at(5), "sound", "Weide 1", 50.0, 10.0),
            ("a", at(6), "pulse", "Weide 1", 50.0, 10.0),
            ("a", at(6), "pulse", "Weide 1", 50.0, 10.0),
            ("b", at(301), "sound", "Paddock", 0.0, 0.0),
            ("c", at(7), "escape", "Ghost", NAN, NAN),
        ],
        columns=["animal", "time", "kind", "fence_name", "lat", "lon"],
    ).assign(n_cues=1, source="events.csv")
    fences = pd.DataFrame(
        [("f1", "Weide 1", at(-1000)), ("f2", "Weide 1", at(-500)), ("f3", "Paddock", at(-500))],
        columns=["fence", "name", "version_time"],
    ).assign(source="fences.csv")
    rings = pd.DataFrame(
        [
            ("f1", "border", 0, square(10.0, 50.0, 0.01)),
            ("f1", "exclusion", 1, square(10.0, 50.0, 0.001)),
            ("f2", "border", 0, square(10.0, 50.0, 0.02)),
            ("f3", "border", 0, square(10.0, 50.0, 0.005)),
        ],
        columns=["fence", "kind", "ring_no", "coordinates"],
    )
    animals = pd.DataFrame({"animal": ["a", "b", "c"], "collar_id": ["c-1", "c-2", None]})
    return ImportBundle(FILES, animals, fixes, events, fences, rings)


class FakeImporter:
    """Recognises any ``*.fake`` file and returns :func:`build_bundle`."""

    name = "fake"

    def detect(self, paths: list) -> float:
        return float(all(path.suffix == ".fake" for path in paths))

    def read(self, paths: list) -> ImportBundle:
        return build_bundle()


def write_fake_files(folder) -> list:
    """Files the :class:`FakeImporter` accepts."""
    paths = [folder / f"{source.name}.fake" for source in FILES]
    for path in paths:
        path.write_text("x\n", encoding="utf-8")
    return paths
