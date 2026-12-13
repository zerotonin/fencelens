# Weather files and loggers

Weather from your own station or any other CSV file is read through a
*weather preset*: a small JSON file that says which column holds what, in
which unit, and how times are written.

```json
{
  "name": "Farm logger",
  "columns": {"time": "TIMESTAMP", "air_temp": "AirT_C_Avg", "rel_humidity": "RH"},
  "units": {"rel_humidity": "fraction"},
  "time_zone": "Etc/GMT-1",
  "time_format": "%Y-%m-%d %H:%M:%S",
  "time_label": "end",
  "licence": "own measurements",
  "attribution": "Weather station of the farm"
}
```

In the import wizard: *Weather files with a preset* on the [weather page](help://import#weather).

Command line: `fencelens-weather file --project study.fencelens --site Farm --preset logger.json w_*.csv`

## Columns and units {#columns}

| Name | Shared unit | Other units allowed |
|---|---|---|
| `time` | | |
| `air_temp` | °C | `K`, `°F` |
| `rel_humidity` | % | `fraction` |
| `wind_speed` | m/s | `km/h` |
| `shortwave_radiation` | W/m² | |
| `precipitation` | mm | |
| `pressure` | hPa | `mbar`, `kPa`, `Pa` |
| `sunshine` | min | `h`, `s` |

`time` and at least one weather column are needed; other columns of the
file are ignored. The [time step](help://glossary#time-step) is the most common step between rows.

## Times {#times}

Times with an offset (`2026-06-01T10:00:00+02:00`) need no `time_zone`.
Times without an offset need the `time_zone` the logger clock runs in.
Loggers often keep winter time all year: use `Etc/GMT-1` for UTC+1
without summer time (the sign is reversed in these names).

fencelens stores each time at the *end* of its interval, so that a rain sum
from 10:00 to 10:10 is stored at 10:10. If the logger writes the start of
the interval, set `"time_label": "start"` and the times are moved by one
step. The preset is stored with the weather, so later readers can see
which units and clock zone were applied.
