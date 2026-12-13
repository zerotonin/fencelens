# <img src="src/fencelens/resources/icons/fencelens.svg" alt="fencelens logo" height="40"> fencelens

[![tests](https://github.com/zerotonin/fencelens/actions/workflows/tests.yml/badge.svg)](https://github.com/zerotonin/fencelens/actions/workflows/tests.yml)
[![lint](https://github.com/zerotonin/fencelens/actions/workflows/lint.yml/badge.svg)](https://github.com/zerotonin/fencelens/actions/workflows/lint.yml)
[![docs](https://github.com/zerotonin/fencelens/actions/workflows/docs.yml/badge.svg)](https://zerotonin.github.io/fencelens/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Desktop application to import, check and explore virtual-fencing collar
data from different vendors, together with weather and space weather.
The interface runs in English and German.

**Status:** pre-alpha. Data import from Monil, from eShepherd files merged
by ATB and from any CSV through a column mapping, with weather (DWD,
Open-Meteo, logger files) and space weather (GFZ), works in the import
wizard and on the command line. The dashboard plays a site back: the herd on the
map against the fence active at each moment, panels for time, fence,
animal, weather and space weather, and the whole recording as a timeline.

Documentation, including the developer guide for adding a vendor:
<https://zerotonin.github.io/fencelens/>

## Install for development

```bash
conda env create -f environment.yml
conda activate fencelens
fencelens
```

On GNOME and other Wayland desktops the taskbar shows the fencelens logo
only once its desktop entry is installed: run `fencelens-desktop-entry`
once (it also adds fencelens to the app menu; `--remove` takes it out
again; run it again after installing fencelens in another environment).
Windows, macOS and X11 show the logo without it.

## The desktop app

```bash
fencelens
```

On the first start the help opens on *Getting started*. *Help → Open demo
project* opens a made-up site (ten animals, two weeks, three fence
versions, escapes, a hot spell and a geomagnetic storm) to try everything
without your own data; it is built in your data folder the first time.

*File → Import data…* imports the export files of one site into a project
file and derives its measures; *File → Open project…* opens a project and
plays its sites back. A map background from OpenStreetMap is on by
default; downloading tiles tells the tile server where the site is, so
the status bar says so each time, and *View* switches it off. Every
control has a tooltip, Shift+F1 explains
it, F1 opens the help.

## Import data

```bash
fencelens-import --project study.fencelens --site Hilltop hilltop_*.csv
fencelens-report study.fencelens --language de
```

The format is detected from the column names. For CSV files of other
systems, pass a column mapping with `--mapping preset.json`.

## Weather and space weather

```bash
fencelens-weather dwd --project study.fencelens --site Hilltop --online
fencelens-spaceweather gfz --project study.fencelens --online
```

Sources: German Weather Service stations (DWD), ERA5 via Open-Meteo, your
own logger files through a weather preset, and GFZ Potsdam geomagnetic
indices (Hp30, ap30, Kp). Without `--online` nothing is sent; the command
says what it would send. DWD requests name only a station id, Open-Meteo
gets the site centre rounded to 0.1°, and GFZ only the dates.

## Fence timeline and daily measures

```bash
fencelens-derive --project study.fencelens --csv results
```

Works out which fence was active when, finds escape episodes in the
positions and writes one row per animal and day (cues, success ratio,
share outside, distance walked, THI, adjusted THI, Hp30 storm days). The
report flags stretches where the active fence cannot be dated.

## Checks

Every change must pass the full gate, which CI runs as well:

```bash
bash scripts/redteam.sh
```

It runs ruff (lint and format), size and encoding checks, import
contracts, a dead-code scan, a check for machine-specific paths and data
files, and the tests with coverage.

## Licence and citation

MIT licence. Please cite fencelens using the metadata in
[`CITATION.cff`](CITATION.cff).
