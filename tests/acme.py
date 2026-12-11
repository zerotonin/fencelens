# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — acme                                                ║
# ║  « local times, beeps and zaps »                                 ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  The developer guide's worked example; not registered.           ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Acme exports: one positions CSV and one events CSV per site.

A made-up vendor and the worked example of the developer guide
(``docs/developer/adding_a_vendor.md``). It is not registered in
``IMPORTERS``; the conformance tests check it like a real vendor.

Quirks handled here and nowhere else:

- Times are local wall-clock times in Europe/Berlin, written ``31/05/2026 23:59``.
- Cue words: ``beep`` is a sound cue, ``zap`` a pulse; each row is one cue.
- The ``Zone`` of an event becomes its fence name; the export has no fence polygons.
- ``Tag`` is the collar; events name only the cow.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from fencelens.importers.assemble import build_animals, build_empty_fences
from fencelens.importers.files import FileRoles, assign_files, score_files
from fencelens.importers.parsing import (
    LocalTimes,
    load_csv_text,
    map_words,
    parse_local_times_per_animal,
    parse_numbers,
    require_values,
)
from fencelens.model.bundle import ImportBundle, SourceFile
from fencelens.model.vocabulary import CueKind

POSITION_COLUMNS = {
    "animal": "Cow",
    "collar_id": "Tag",
    "time": "Timestamp",
    "lat": "Lat",
    "lon": "Lon",
}
EVENT_COLUMNS = {
    "animal": "Cow",
    "time": "Timestamp",
    "kind": "Signal",
    "fence_name": "Zone",
    "lat": "Lat",
    "lon": "Lon",
}
CUE_WORDS = {"beep": CueKind.SOUND.value, "zap": CueKind.PULSE.value}
LOCAL = LocalTimes("Europe/Berlin", "%d/%m/%Y %H:%M")
ROLES = FileRoles.from_maps("Acme", {"fixes": POSITION_COLUMNS, "cue_events": EVENT_COLUMNS})


class AcmeImporter:
    """Reads the positions and events CSV of an Acme export."""

    name = "acme"

    def detect(self, paths: list[Path]) -> float:
        """How well the headers of ``paths`` fit Acme's positions and events files."""
        return score_files(paths, ROLES)

    def read(self, paths: list[Path]) -> ImportBundle:
        """Read one site's positions and events files."""
        files = assign_files(paths, ROLES)
        fixes = load_positions(files["fixes"])
        events = load_events(files["cue_events"])
        fences, rings = build_empty_fences()
        return ImportBundle(
            source_files=tuple(SourceFile.from_path(path) for path in files.values()),
            animals=build_animals(fixes, events),
            fixes=fixes.drop(columns="collar_id"),
            cue_events=events,
            fences=fences,
            fence_rings=rings,
        )


def load_positions(path: Path) -> pd.DataFrame:
    source = path.name
    frame = load_csv_text(path, list(POSITION_COLUMNS.values()))
    require_values(frame[POSITION_COLUMNS["animal"]], source)
    return pd.DataFrame(
        {
            "animal": frame[POSITION_COLUMNS["animal"]].str.strip(),
            "collar_id": frame[POSITION_COLUMNS["collar_id"]].str.strip(),
            "time": parse_local_times_per_animal(
                frame[[POSITION_COLUMNS["animal"], POSITION_COLUMNS["time"]]], LOCAL, source
            ),
            "lat": parse_numbers(frame[POSITION_COLUMNS["lat"]], source),
            "lon": parse_numbers(frame[POSITION_COLUMNS["lon"]], source),
            "source": source,
        }
    )


def load_events(path: Path) -> pd.DataFrame:
    source = path.name
    frame = load_csv_text(path, list(EVENT_COLUMNS.values()))
    require_values(frame[EVENT_COLUMNS["animal"]], source)
    zones = frame[EVENT_COLUMNS["fence_name"]].str.strip()
    return pd.DataFrame(
        {
            "animal": frame[EVENT_COLUMNS["animal"]].str.strip(),
            "time": parse_local_times_per_animal(
                frame[[EVENT_COLUMNS["animal"], EVENT_COLUMNS["time"]]], LOCAL, source
            ),
            "kind": map_words(frame[EVENT_COLUMNS["kind"]], CUE_WORDS, source),
            "n_cues": 1,
            "fence_name": zones.where(zones != ""),
            "lat": parse_numbers(frame[EVENT_COLUMNS["lat"]], source),
            "lon": parse_numbers(frame[EVENT_COLUMNS["lon"]], source),
            "source": source,
        }
    )
