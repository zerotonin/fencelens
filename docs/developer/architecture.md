# Architecture

```text
gui | cli          front ends: show and ask, never parse vendor files
   ↓
playback           a site on time steps × animals, series and panel rows (no Qt)
   ↓
measures           daily table per animal, weather per variable, derive pipeline
   ↓
fences             timeline of the active fence, positions inside/outside, escapes
   ↓
importers          vendors/<vendor>.py → ImportBundle → clean-up → report
weather            dwd, open_meteo, files → SeriesBundle
spaceweather       gfz, files → SeriesBundle
   ↓
model              bundle, series, checks, report, project file (SQLite)
```

`parsing` (reading CSV text, times and numbers) and `net` (the only code
that talks HTTP) sit beside the layers and are used by all three middle
packages.

Import contracts (checked by `lint-imports` in every CI run):

- Only `fencelens.gui` imports Qt or the GUI.
- Front ends use playback, playback uses measures, measures use fences,
  fences use importers and weather, all use the model; never upwards.
- Only `fencelens.gui` imports pyqtgraph.
- Vendor modules in `fencelens.importers.vendors` never import each other.
- Vendor modules do not import the clean-up or the pipeline; they return a
  bundle and stop there.
- Weather and space-weather providers never import each other.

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

## Weather and space weather

| Table | Columns |
|---|---|
| `weather_sources` | site, provider, label, interval, licence, attribution, what was sent, station, position, distance, primary flag, report |
| `weather` | source, time, air_temp, rel_humidity, wind_speed, shortwave_radiation, precipitation, pressure, sunshine |
| `space_weather_sources` | provider, label, interval, licence, attribution, what was sent, report |
| `space_weather` | source, time, hp30, ap30, kp |

Each source keeps its own time grid; nothing is resampled at import.
Weather times label the end of the interval for sums and means; space
weather times label the start of the index interval, as GFZ publishes
them ({py:mod}`fencelens.model.series`). A
site may have several weather sources (a second station for what the
first lacks); one is primary. THI is computed on reading
({py:mod}`fencelens.weather.thi`), not stored.

## Derived measures

`fencelens-derive` reads one site's rows with
{py:meth}`~fencelens.model.project.ProjectFile.load_site_inputs`
(a {py:class}`~fencelens.model.derived.SiteInputs`), and
{py:func}`~fencelens.measures.pipeline.run_derive` turns them into a
{py:class}`~fencelens.model.derived.DerivedSite`:

1. {py:func}`~fencelens.fences.timeline.build_fence_timeline`: clear,
   switching and unknown periods with the active fence version.
2. {py:func}`~fencelens.fences.positions.place_fixes`: every position
   against its period's fence, in local metres around the site centre.
3. {py:func}`~fencelens.fences.positions.find_escape_episodes`.
4. {py:func}`~fencelens.measures.daily.build_daily_table`, with weather
   combined per variable and hour
   ({py:mod}`fencelens.measures.weather`) on local calendar days
   ({py:mod}`fencelens.measures.calendar`).

| Table | Columns |
|---|---|
| `fence_periods` | site, start, end, status, fence name, fence version, candidates (JSON), events |
| `escape_episodes` | animal, start, end, positions, deepest point (m), fence version |
| `daily_measures` | animal, day, and the columns in {py:data}`~fencelens.model.derived.DAILY_COLUMNS` |
| `derive_reports` | site, report |

All four are replaced for a site in one transaction on each run; they
are results, never edited by hand. If a fencelens version changes their
columns, they are recreated empty when a project is opened, without a
format bump; deriving again fills them. Format upgrades of the stored
data run as one transaction, so a failed upgrade leaves the file as it
was. Days are stored as local dates
(`YYYY-MM-DD`), times in UTC like everywhere else. Thresholds (sync
overlap, ambiguity, silence, escape depth, storm Hp30) live in
{py:mod}`fencelens.constants`.

## Playback

`playback.view.build_site_view` turns a site's inputs and stored derived
tables into arrays indexed [time step, animal]: local metres, place and
depth against the fence version active at each position's time, cues per
kind and their running totals, the last step with a position (for holding
an animal on the map), hourly weather and held space weather.
`playback.series` and `playback.rows` compute everything the dashboard
shows from these arrays, so the numbers on screen are tested without Qt;
the widgets in `gui.dashboard` only draw them. Loading runs on Qt's thread
pool (`gui.worker`); each job opens the project file itself, because a
SQLite connection belongs to the thread that opened it.

