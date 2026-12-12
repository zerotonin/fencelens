# fencelens

[![tests](https://github.com/zerotonin/fencelens/actions/workflows/tests.yml/badge.svg)](https://github.com/zerotonin/fencelens/actions/workflows/tests.yml)
[![lint](https://github.com/zerotonin/fencelens/actions/workflows/lint.yml/badge.svg)](https://github.com/zerotonin/fencelens/actions/workflows/lint.yml)
[![docs](https://github.com/zerotonin/fencelens/actions/workflows/docs.yml/badge.svg)](https://zerotonin.github.io/fencelens/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Desktop application to import, check and explore virtual-fencing collar
data from different vendors, together with weather and space weather.
The interface runs in English and German.

**Status:** pre-alpha. Data import from Monil, from eShepherd files merged
by ATB and from any CSV through a column mapping works on the command line;
the import wizard and the dashboard follow.

Documentation, including the developer guide for adding a vendor:
<https://zerotonin.github.io/fencelens/>

## Install for development

```bash
conda env create -f environment.yml
conda activate fencelens
fencelens
```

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
