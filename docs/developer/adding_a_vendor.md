# Adding a vendor

A new vendor format should touch five places and nothing else. If you
find you need to change anything outside them, that is a design problem:
report it instead of working around it.

| # | Where | What |
|---|---|---|
| 1 | `src/fencelens/importers/vendors/<vendor>.py` | the importer |
| 2 | `IMPORTERS` in `src/fencelens/importers/__init__.py` | one line |
| 3 | `tests/fixtures/vendors/<vendor>/` | small synthetic CSV files |
| 4 | `tests/test_importer_<vendor>.py` | tests of this vendor's quirks |
| 5 | `src/fencelens/resources/help/{en,de}/vendors/<vendor>.md` | help pages |

Use a lower-case module name; it is also the importer's `name`, the
fixture folder and the help page name.

## 0. Before you start

Work in your own checkout with its own environment, installed from that
checkout: `pip install -e ".[dev]"`. The gate tests the checkout it is run
from (`scripts/redteam.sh` puts `src/` first on the path), but your editor
and a bare `pytest` use whatever is installed.

The complete worked example is the made-up vendor Acme: `tests/acme.py`,
its fixture `tests/fixtures/vendors/acme/` and `tests/test_importer_acme.py`.
It lives under `tests/` so that it is checked like a real vendor but never
offered to users. Copy it to `src/fencelens/importers/vendors/<vendor>.py`
and change what differs.

## 1. The importer module

An importer has a `name` and two methods (see
{py:class}`~fencelens.importers.base.Importer`):

- `detect(paths)` returns how sure it is, from 0 to 1, that the files are
  this vendor's.
- `read(paths)` returns an {py:class}`~fencelens.model.bundle.ImportBundle`.

Start the module like every other: the banner (see the coding rules),
a docstring that lists every quirk of the format, and
`from __future__ import annotations`.

### Which file is which

Do not write your own file sorting. Describe the files as *roles* with the
columns each must have, and let {py:mod}`fencelens.importers.files` do the
rest:

```python
POSITION_COLUMNS = {
    "animal": "Cow",
    "collar_id": "Tag",
    "time": "Timestamp",
    "lat": "Lat",
    "lon": "Lon",
}
EVENT_COLUMNS = {"animal": "Cow", "time": "Timestamp", "kind": "Signal"}
ROLES = FileRoles.from_maps("Acme", {"fixes": POSITION_COLUMNS, "cue_events": EVENT_COLUMNS})
```

- `score_files(paths, ROLES)` is the whole of `detect`. A file with half
  or more of a role's columns counts, so a renamed column still leads to
  your importer and to a message that names it.
- `assign_files(paths, ROLES)` returns role → file. A file takes the most
  specific role it fits (an events file that also has the position columns
  is an events file); a file can fill two unrelated roles (a combined
  export); a file that fits no role is named with the columns it lacks.
- `FileRoles.from_maps` makes every role required. Build `FileRoles`
  directly to make a role optional.

### What `read` must return

Six tables with exactly these columns (see
{py:mod}`fencelens.model.bundle`):

| Table | Columns | Notes |
|---|---|---|
| `fixes` | animal, time, lat, lon, source | `source` is the file name |
| `cue_events` | animal, time, kind, n_cues, fence_name, lat, lon, source | `kind` from `CueKind`; set `n_cues` to 1 if each row is one cue; `fence_name`, `lat`, `lon` may be empty |
| `animals` | animal, collar_id | from `build_animals` |
| `fences`, `fence_rings` | see the bundle module | `build_empty_fences()` if the export has none |
| `source_files` | `SourceFile.from_path(path)` per file read | |

`build_animals(fixes, events)` needs a `collar_id` column in the fixes
frame you pass it (empty cells if the export has no collars); drop it
before handing over the fixes. Only `animals` and `fixes` must have rows.

### Shared helpers

| Need | Helper |
|---|---|
| read a CSV as text | `load_csv_text` in `importers.parsing` |
| times with an offset or `Z` | `parse_utc_times` |
| times without an offset | `parse_local_times` with `LocalTimes(time_zone, time_format)` |
| decimal numbers | `parse_numbers` |
| counts per interval | `parse_counts` (`minimum=1` where 0 is impossible) |
| vendor words → shared words | `map_words` with a dict to `CueKind` values |
| cells that must be filled | `require_values` |
| the animal list (one collar per animal) | `build_animals` in `importers.assemble` |
| fence rings from corner rows | `build_rings` |
| cue counts per interval → events | `build_counted_events` |
| no fences or no events in the export | `build_empty_fences`, `build_empty_events` |
| file identity (hash, size) | `SourceFile.from_path` in `model.bundle` |

Pass columns to the parsers with the vendor's own column names. Errors
then quote the column as it is written in the file, with the row, so the
user can find it.

Local times: a time in the hour that repeats at the autumn clock change
cannot be placed and stops the import, naming the row. If your vendor
writes local times, say so on its help page.

### Rules

- Do not import another vendor's module, the clean-up or the pipeline
  (the import contracts fail).
- Raise {py:class}`~fencelens.errors.ImportFormatError` with the file name
  for anything wrong in the data; never return a half-read bundle.
- Map every vendor word explicitly. An unknown word must stop the import,
  never fall back to a guess.
- Leave clean-up to the shared clean-up: do not drop duplicates or odd
  positions in the importer. Repeated rows (also repeated counts of one
  minute) are removed there, once for every vendor.

## 2. Register it

Add an instance to `IMPORTERS` in `src/fencelens/importers/__init__.py`.
Detection then considers it for every import.

## 3. Fixture

Put a few synthetic rows per file into `tests/fixtures/vendors/<vendor>/`,
with the vendor's real column names and made-up values: no real animal
ids, collar numbers or coordinates. Include each quirk once (for example a
local time, a vendor word, an empty optional cell). The conformance tests
read every `*.csv` in this folder.

## 4. Tests

The conformance tests (`tests/test_importers_conformance.py`) run for every
registered importer without changes: detection of its own fixture and no
other, a valid bundle, a clear error for a foreign file, and a full import
into a project file.

Write `tests/test_importer_<vendor>.py` for this vendor's quirks only:
word mapping, time handling, ids, and that broken input names the file
and row.

## 5. Help pages

Write `vendors/<vendor>.md` in English and German. Start with a heading
(it becomes the link text in the help index, which lists vendor pages by
itself), then a table of the columns read, a section
`## What fencelens does with them {#handling}` and, if any,
`## Open questions {#open-questions}`. Both languages need the same
sections; a test checks this.

## Check

```bash
ruff format .
bash scripts/redteam.sh
```

The gate only *checks* formatting, so run `ruff format` first. The gate
must pass before you commit.
