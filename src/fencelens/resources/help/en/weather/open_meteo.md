# Open-Meteo (ERA5 reanalysis)

Hourly weather for any place on Earth from the ERA5 reanalysis, served by
Open-Meteo (CC BY 4.0, free for non-commercial use). Useful outside
Germany or where no station is near.

In the import wizard: *Open-Meteo (ERA5), online* on the [weather page](help://import#weather).

Command line: `fencelens-weather open-meteo --project study.fencelens --site Farm --online`

## What is sent {#privacy}

The site centre rounded to 0.1° (about 10 km) and the dates of the study
period. Nothing else about the site is sent. Ask the data owner before you
use this source for sites whose location is confidential.

## Variables and units {#variables}

Air temperature (°C), relative humidity (%), wind speed (m/s), global
radiation (W/m²), precipitation (mm per hour), surface pressure (hPa) and
sunshine duration (min per hour). Times are UTC. Reanalysis values are
model estimates for a grid cell of about 30 km, not measurements.
