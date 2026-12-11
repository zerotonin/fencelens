# Architecture

```text
gui | cli          front ends: show and ask, never parse vendor files
   ↓
importers          vendors/<vendor>.py → ImportBundle → clean-up → report
   ↓
model              bundle, report, project file (SQLite), vocabulary
```

Import contracts (checked by `lint-imports` in every CI run):

- Only `fencelens.gui` imports Qt or the GUI.
- Front ends use importers, importers use the model, never upwards.
- Vendor modules in `fencelens.importers.vendors` never import each other.
- Vendor modules do not import the clean-up or the pipeline; they return a
  bundle and stop there.

## The path of one import

1. `detect_importer` asks every registered importer how sure it is that
   the files are its format (0 to 1) and picks the best. Below 0.9, the
   closest importer reads the files anyway, so its error names the file
   and the columns that do not fit.
2. The importer reads the files and returns an
   {py:class}`~fencelens.model.bundle.ImportBundle`: shared tables in shared
   column names, times in UTC.
3. {py:func}`~fencelens.model.bundle.validate_bundle` checks types,
   references and rings. A failure here is a bug in the importer.
4. {py:func}`~fencelens.importers.cleanup.clean_bundle` removes rows that
   cannot be true and collects findings, the same way for every vendor.
5. The project file stores the site, its rows, the source-file hashes and
   the import report in one transaction.

## Shared tables

| Table | Columns |
|---|---|
| `animals` | animal, collar_id |
| `fixes` | animal, time, lat, lon, source |
| `cue_events` | animal, time, kind, n_cues, fence_name, lat, lon, source |
| `fences` | fence, name, version_time, source |
| `fence_rings` | fence, kind, ring_no, coordinates |

`animals` and `fixes` must have rows; the others may be empty when a
vendor's export lacks them.
