# German Weather Service (DWD)

Ten-minute observations from the DWD station network (DWD Open Data,
CC BY 4.0, "Source: Deutscher Wetterdienst").

In the import wizard: *German Weather Service (DWD), online* on the [weather page](help://import#weather).

Command line: `fencelens-weather dwd --project study.fencelens --site Hilltop --online`

## What is sent {#privacy}

fencelens downloads the complete station lists and chooses the station on
your computer. The files it then downloads name only the station id;
nothing about the site's position leaves your computer.

## Which station {#station}

The nearest station that measures air temperature during the study period
is used. Other variables (wind, precipitation, radiation, sunshine) come
from the same station if it measures them. If it does not, they stay
empty and the report names the nearest station that has them. Add that
station as a second source with `--station`, for example
`--station 00433`.

A station more than 30 km away is reported, as its weather may differ
from the site's.

## Variables and units {#variables}

| Variable | DWD column | Unit in fencelens |
|---|---|---|
| Air temperature | `TT_10` | °C |
| Relative humidity | `RF_10` | % |
| Air pressure (station height) | `PP_10` | hPa |
| Wind speed | `FF_10` | m/s |
| Precipitation | `RWS_10` | mm per 10 min |
| Global radiation | `GS_10` | W/m² (from J/cm² per 10 min) |
| Sunshine duration | `SD_10` | min per 10 min (from hours) |

Times are UTC; before 2000 the DWD used MEZ (UTC+1), which fencelens
converts. Sums and means belong to the ten minutes ending at the time
shown. Quality-checked historical files are preferred over recent ones.
