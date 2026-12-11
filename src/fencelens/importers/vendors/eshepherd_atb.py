# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — importers.vendors.eshepherd_atb                     ║
# ║  « one row per heifer and minute »                               ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  ATB's merged eShepherd file: fixes and cue counts.              ║
# ╚══════════════════════════════════════════════════════════════════╝
"""eShepherd data as merged by ATB: one CSV, one row per animal and minute.

Quirks handled here and nowhere else:

- Animals are identified by ``LOM_X`` (the ear-tag number), collars by
  ``Neckband_Number``.
- Times: ``Unix_Timestamp`` is UTC with an offset; the ``Time`` column is
  local time and is not read.
- Cues are counts per minute (``Audio_Stimulus_Distinctive``,
  ``Pulse_Stimulus_Distinctive``), derived by ATB from the collar's running
  totals; each minute with cues becomes one cue-event row per kind. A
  negative count (the running total was reset) counts as 0 and is reported.
- The file holds no fence polygons, only the parcel name
  (``eShepherd parcel activation``), which becomes the fence name of events.
- Weather, the animal register, parcel log, fence distances, activity and
  ATB's own derived columns are not read (dev plan, Decisions D28).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from fencelens.importers.assemble import build_animals, build_counted_events, build_empty_fences
from fencelens.importers.files import FileRoles, assign_files, score_files
from fencelens.importers.parsing import (
    load_csv_text,
    parse_counts,
    parse_numbers,
    parse_utc_times,
    require_values,
)
from fencelens.model.bundle import ImportBundle, SourceFile
from fencelens.model.report import Finding
from fencelens.model.vocabulary import CueKind

COLUMNS = {
    "time": "Unix_Timestamp",
    "animal": "LOM_X",
    "collar_id": "Neckband_Number",
    "lat": "GNSS_Latitude",
    "lon": "GNSS_Longitude",
    "fence_name": "eShepherd parcel activation",
}
CUE_COLUMNS = {
    CueKind.SOUND.value: "Audio_Stimulus_Distinctive",
    CueKind.PULSE.value: "Pulse_Stimulus_Distinctive",
}
ROLES = FileRoles.from_maps("ATB eShepherd", {"merge": {**COLUMNS, **CUE_COLUMNS}})


class EShepherdAtbImporter:
    """Reads ATB's merged eShepherd file (heifer trial layout); one trial at a time."""

    name = "eshepherd_atb"

    def detect(self, paths: list[Path]) -> float:
        """How well the headers of ``paths`` fit the merged file."""
        return score_files(paths, ROLES)

    def read(self, paths: list[Path]) -> ImportBundle:
        """Read one merged file into fixes, cue events and animals."""
        path = assign_files(paths, ROLES)["merge"]
        rows, resets = load_minutes(path)
        events = build_counted_events(rows, {kind: rows[kind] for kind in CUE_COLUMNS})
        fences, rings = build_empty_fences()
        return ImportBundle(
            source_files=(SourceFile.from_path(path),),
            animals=build_animals(rows, events),
            fixes=rows[["animal", "time", "lat", "lon", "source"]],
            cue_events=events,
            fences=fences,
            fence_rings=rings,
            findings=(resets,),
        )


def load_minutes(path: Path) -> tuple[pd.DataFrame, Finding]:
    """One row per animal and minute with position, parcel name and cue counts.

    Also returns the finding on counter resets.
    """
    source = path.name
    frame = load_csv_text(path, sorted(ROLES.columns["merge"]))
    for shared in ("animal", "collar_id"):
        require_values(frame[COLUMNS[shared]], source)
    counts, resets = parse_cue_counts(frame, source)
    parcels = frame[COLUMNS["fence_name"]].str.strip()
    rows = pd.DataFrame(
        {
            "animal": frame[COLUMNS["animal"]].str.strip(),
            "collar_id": frame[COLUMNS["collar_id"]].str.strip(),
            "time": parse_utc_times(frame[COLUMNS["time"]], source),
            "lat": parse_numbers(frame[COLUMNS["lat"]], source),
            "lon": parse_numbers(frame[COLUMNS["lon"]], source),
            "fence_name": parcels.replace("", np.nan),
            **counts,
            "source": source,
        }
    )
    return rows, resets


def parse_cue_counts(frame: pd.DataFrame, source: str) -> tuple[dict[str, pd.Series], Finding]:
    """Cue counts per kind; a negative count is a counter reset and counts as 0."""
    counts, n_resets = {}, 0
    for kind, column in CUE_COLUMNS.items():
        is_reset = parse_numbers(frame[column], source) < 0
        n_resets += int(is_reset.sum())
        counts[kind] = parse_counts(frame[column].where(~is_reset, "0"), source)
    return counts, Finding("counter_resets", n_resets)
