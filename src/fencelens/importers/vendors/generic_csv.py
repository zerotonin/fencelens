# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — importers.vendors.generic_csv                       ║
# ║  « any layout, one preset »                                      ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Positions and cue events through a column mapping.              ║
# ╚══════════════════════════════════════════════════════════════════╝
"""CSV files of any layout, read through a saved column mapping.

Not picked by automatic detection: the user (or ``fencelens-import
--mapping``) chooses a preset, see :mod:`fencelens.importers.mapping`.

Positions and cue events may come in two files or in one combined file. In
a combined file, rows with an empty cue cell are positions only. When the
preset maps cue events, a file with them is required. Rows with a cue count
of 0 are not events.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from fencelens.importers.assemble import build_animals, build_empty_events, build_empty_fences
from fencelens.importers.files import FileRoles, assign_files, score_files
from fencelens.importers.mapping import ColumnMapping, TableMapping
from fencelens.importers.parsing import (
    load_csv_text,
    map_words,
    parse_counts,
    parse_local_times_per_animal,
    parse_numbers,
    parse_utc_times,
    require_values,
)
from fencelens.model.bundle import ImportBundle, SourceFile


class GenericCsvImporter:
    """Reads one positions file and, if mapped, cue events (own file or combined)."""

    name = "generic_csv"

    def __init__(self, mapping: ColumnMapping) -> None:
        self.mapping = mapping
        columns = {
            table: frozenset(section.columns.values()) for table, section in self.tables().items()
        }
        self.roles = FileRoles("column-mapping", columns, frozenset(columns))

    def tables(self) -> dict[str, TableMapping]:
        mapped = {"fixes": self.mapping.fixes, "cue_events": self.mapping.cue_events}
        return {table: section for table, section in mapped.items() if section is not None}

    def detect(self, paths: list[Path]) -> float:
        """How well the headers of ``paths`` fit the mapped tables."""
        return score_files(paths, self.roles)

    def read(self, paths: list[Path]) -> ImportBundle:
        """Read the mapped files into shared tables."""
        files = assign_files(paths, self.roles)
        fixes = load_fixes(files["fixes"], self.mapping.fixes)
        events = self.load_events(files) if "cue_events" in files else build_empty_events()
        fences, rings = build_empty_fences()
        return ImportBundle(
            source_files=tuple(
                SourceFile.from_path(path) for path in dict.fromkeys(files.values())
            ),
            animals=build_animals(fixes, events),
            fixes=fixes.drop(columns="collar_id"),
            cue_events=events,
            fences=fences,
            fence_rings=rings,
        )

    def load_events(self, files: dict[str, Path]) -> pd.DataFrame:
        """Cue events; in a combined file only the rows that name a cue."""
        section = self.mapping.cue_events
        path = files["cue_events"]
        frame = load_csv_text(path, sorted(set(section.columns.values())))
        frame = frame.assign(utc=parse_times(frame, section, path.name))
        if path == files["fixes"]:
            frame = frame[frame[section.columns["kind"]].str.strip() != ""]
        return parse_events(frame, section, path.name)


def parse_times(frame: pd.DataFrame, section: TableMapping, source: str) -> pd.Series:
    """UTC times of every row; local times are placed per animal at clock changes."""
    columns = section.columns
    if section.time_zone is None:
        return parse_utc_times(frame[columns["time"]], source, section.time_format)
    pair = frame[[columns["animal"], columns["time"]]]
    return parse_local_times_per_animal(pair, section.local_times(), source)


def optional_column(frame: pd.DataFrame, section: TableMapping, shared: str) -> pd.Series:
    """The mapped column as text, or empty cells when it is not mapped."""
    if shared in section.columns:
        return frame[section.columns[shared]]
    return pd.Series("", index=frame.index, dtype=str, name=shared)


def load_fixes(path: Path, section: TableMapping) -> pd.DataFrame:
    source = path.name
    frame = load_csv_text(path, sorted(set(section.columns.values())))
    columns = section.columns
    require_values(frame[columns["animal"]], source)
    collars = optional_column(frame, section, "collar_id").str.strip()
    return pd.DataFrame(
        {
            "animal": frame[columns["animal"]].str.strip(),
            "collar_id": collars.replace("", np.nan),
            "time": parse_times(frame, section, source),
            "lat": parse_numbers(frame[columns["lat"]], source),
            "lon": parse_numbers(frame[columns["lon"]], source),
            "source": source,
        }
    )


def parse_events(frame: pd.DataFrame, section: TableMapping, source: str) -> pd.DataFrame:
    columns = section.columns
    require_values(frame[columns["animal"]], source)
    counts = optional_column(frame, section, "n_cues").str.strip().replace("", "1")
    fence_names = optional_column(frame, section, "fence_name").str.strip()
    events = pd.DataFrame(
        {
            "animal": frame[columns["animal"]].str.strip(),
            "time": frame["utc"],
            "kind": map_words(frame[columns["kind"]], section.words, source),
            "n_cues": parse_counts(counts, source),
            "fence_name": fence_names.replace("", np.nan),
            "lat": parse_numbers(optional_column(frame, section, "lat"), source),
            "lon": parse_numbers(optional_column(frame, section, "lon"), source),
            "source": source,
        }
    )
    return events[events["n_cues"] > 0].reset_index(drop=True)
