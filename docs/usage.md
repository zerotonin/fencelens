# The dashboard

Start the desktop app with `fencelens`. On GNOME and other Wayland
desktops, run `fencelens-desktop-entry` once so the taskbar shows the
fencelens logo; it writes a desktop entry and the icon to your data
folder (`$XDG_DATA_HOME`, by default `.local/share` in your home folder)
and puts fencelens in the app menu, and `fencelens-desktop-entry
--remove` deletes both. The entry starts the fencelens of the environment
it was run from: run it again after reinstalling. Windows, macOS and X11
show the logo without it.

On the first start the help opens on *Getting started*. *Help → Open demo
project* opens a demo project with made-up data, built in your data folder
the first time; nothing in it is real, so it can be shared and shown.
The help's screenshots are taken from it: after changing the window or
the demo, run `QT_QPA_PLATFORM=offscreen PYTHONPATH=src python scripts/make_screenshots.py`
from the checkout's folder.

*File → Import data…* (or *Import data…* in a window without a project)
opens the import wizard: project file; a new site with its collar files,
or a site already in the project; weather (DWD, Open-Meteo or files with a
preset); space weather (GFZ or files); run. *File → Open project…* opens a
project, and the site picker chooses which site to play back.

- **Playback:** Space plays and pauses, the arrow keys step, Ctrl+arrows
  jump to the previous or next cue. One time step is the site's usual fix
  interval; an animal stays on the map at its last position for up to
  30 minutes, drawn faded.
- **Map:** dots coloured by place against the fence active then (inside,
  outside, exclusion zone, fence not known); the active fence version is
  drawn and switches during playback. The first view covers the central
  98 % of positions, so collars switched on far away do not zoom it out.
- **Panels:** time (local and UTC), fence period, selected animal, herd
  table, weather and space weather; panels without data are hidden.
- **Timeline:** hourly cues, share of expected positions, temperature and
  THI, Hp30, share of positions outside and distance walked per animal, on
  the site's local time axis; shaded where the fence is
  unsure, GNSS is degraded or every collar is silent. Click a plot to jump
  there; choose the plots under *View → Timeline plots*.
- **Export:** *File → Export view…* writes the map and the timeline as PNG
  and SVG (text editable), with CSV tables of the herd at the current time
  and of the hourly series.
- **Map background:** on by default, switch it off under *View*. A
  download reveals the site's location and your IP address to the tile
  server, and the status bar says so each time; at most 64 OpenStreetMap
  tiles per site (coarser zoom for large sites), kept in the user cache,
  credited on the map.
- **Import wizard:** nothing is sent unless an online source is chosen,
  and the page then says what it sends. Starting the run is final (no
  Back; Cancel does nothing while it runs). A failed collar import adds
  nothing; a failed weather or space-weather step keeps the site and says
  why; if only deriving fails, the site is kept and the dashboard offers
  to derive it again.

# Importing data

fencelens keeps a study in one *project file* (`*.fencelens`), with one
*site* per import. The import checks the data and prints a report that is
stored with the site.

```bash
fencelens-import --project study.fencelens --site Hilltop hilltop_*.csv
fencelens-report study.fencelens --language de
```

- `--site` names the site; it must be new in the project.
- `--time-zone` is the site's local time zone (default `Europe/Berlin`);
  reports show local times in it. Data are stored in UTC.
- `--mapping preset.json` reads CSV files of systems fencelens does not
  know, through a column mapping (see the help page *CSV files of other
  systems* inside the program).

The format of known systems is detected from the column names, not from
the file names. Supported so far:

| System | Files |
|---|---|
| Monil | GNSS, events and fences CSV of one site |
| eShepherd, merged by ATB | one CSV with one row per animal and minute |
| Any other | CSV files read through a column mapping |

## The import report

The report lists what was removed (rows that cannot be true: impossible
coordinates, repeated rows) and what should be checked but was kept (gaps,
animals with few positions, positions far from the site, fence names used
for several versions). Removing more is left to the user.

# Weather and space weather

Each site gets weather from one or more sources. The first source of a
site is its *primary* source, used in analyses; choose another with
`primary`. Space weather (Hp30, ap30, Kp) is one series for the whole
project. Every source keeps its licence and attribution, and a report like
the import report.

```bash
fencelens-weather dwd --project study.fencelens --site Hilltop            # says what it would send
fencelens-weather dwd --project study.fencelens --site Hilltop --online   # fetches
fencelens-weather dwd --project study.fencelens --site Hilltop --station 00433 --online
fencelens-weather list --project study.fencelens
fencelens-weather primary --project study.fencelens --site Hilltop --source "DWD 00433 Berlin-Tempelhof"
fencelens-spaceweather gfz --project study.fencelens --online
```

Nothing is fetched without `--online`.

| Source | Sends | Licence |
|---|---|---|
| `dwd`: German Weather Service, 10 min | station id only; the station is chosen on your computer | CC BY 4.0 |
| `open-meteo`: ERA5 reanalysis, hourly | site centre rounded to 0.1° and the dates | CC BY 4.0 |
| `file`: your own logger or any CSV, through a weather preset | nothing | as you state in the preset |
| `gfz`: GFZ Potsdam geomagnetic indices | first and last day | CC BY 4.0 |

The report lists values cleared as impossible, variables the station does
not measure (with the nearest station that does), gaps, parts of the
study period without data and stations more than 30 km away.

# Fence timeline and daily measures

```bash
fencelens-derive --project study.fencelens                        # every site
fencelens-derive --project study.fencelens --site Hilltop --csv results
fencelens-report study.fencelens                                  # all reports again
```

For each site fencelens works out which fence was active when (from the
fence names in the cue events and the version save times), places every
position inside, outside or in an exclusion zone of that fence, finds
escape episodes (runs outside reaching 10 m deep, starting from inside)
and builds one row per animal and local day: positions, coverage,
distance walked, cues and success ratio, share outside, escape episodes,
air temperature, THI and adjusted THI, rain and the Hp30 storm flag.
Days without positions are left empty, not counted as zero.

The derive report names stretches without a known fence (longer than
12 h), fences silent for more than 3 days, versions saved after their
first events, fences never used, fences without a polygon, versions
without a usable border, fence periods most positions contradict (wrong
polygon, or a fence no longer used), and daily variables no weather source
has. Run derive again after adding or changing weather. Weather is combined per variable, so a
second station can supply what the primary lacks (for example radiation
for the adjusted THI).

`--csv DIR` writes `<site>_fence_periods.csv`, `<site>_daily.csv` and
`<site>_escape_episodes.csv` (UTF-8, times in UTC, days as local dates).
Running derive again replaces the stored results of that site.

