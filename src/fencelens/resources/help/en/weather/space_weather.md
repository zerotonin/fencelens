# Space weather (GFZ Potsdam)

Geomagnetic activity for the whole study period, one series for all
sites: the half-hourly indices [Hp30](help://glossary#hp30) and ap30 and the three-hourly [Kp](help://glossary#kp) from
the GFZ Helmholtz Centre for Geosciences (CC BY 4.0; Kp: Matzka et al.
2021, Hp30 and ap30: Yamazaki et al. 2022).

In the import wizard: *GFZ Potsdam, online* or *GFZ files or a CSV* on the [space-weather page](help://import#space-weather).

Command line: `fencelens-spaceweather gfz --project study.fencelens --online`

## What is sent {#privacy}

Only the first and last day of the study period.

## Files {#files}

Without internet, read the indices from files:

- GFZ JSON files as the web service returns them, one each for Hp30, ap30
  and Kp: `fencelens-spaceweather file --project study.fencelens gfz_*.json`
- a CSV with the columns `time` (with offset, e.g. `2024-07-25T00:00:00Z`)
  and `hp30`, and if known `ap30` and `kp`.

Kp is held for its three hours on the half-hour grid. Missing values
(`-1` in GFZ files) stay empty.
