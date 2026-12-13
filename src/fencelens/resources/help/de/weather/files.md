# Wetterdateien und Logger

Wetter von Deiner eigenen Station oder aus einer anderen CSV-Datei wird
über eine *Wettervorlage* gelesen: eine kleine JSON-Datei, die sagt,
welche Spalte was enthält, in welcher Einheit und wie die Zeiten
geschrieben sind.

```json
{
  "name": "Hof-Logger",
  "columns": {"time": "TIMESTAMP", "air_temp": "AirT_C_Avg", "rel_humidity": "RH"},
  "units": {"rel_humidity": "fraction"},
  "time_zone": "Etc/GMT-1",
  "time_format": "%Y-%m-%d %H:%M:%S",
  "time_label": "end",
  "licence": "eigene Messungen",
  "attribution": "Wetterstation des Betriebs"
}
```

Im Import-Assistenten: *Wetterdateien mit Vorlage* auf der [Wetterseite](help://import#weather).

Kommandozeile: `fencelens-weather file --project studie.fencelens --site Hof --preset logger.json w_*.csv`

## Spalten und Einheiten {#columns}

| Name | Gemeinsame Einheit | Andere erlaubte Einheiten |
|---|---|---|
| `time` | | |
| `air_temp` | °C | `K`, `°F` |
| `rel_humidity` | % | `fraction` |
| `wind_speed` | m/s | `km/h` |
| `shortwave_radiation` | W/m² | |
| `precipitation` | mm | |
| `pressure` | hPa | `mbar`, `kPa`, `Pa` |
| `sunshine` | min | `h`, `s` |

`time` und mindestens eine Wetterspalte sind nötig; andere Spalten der
Datei werden übergangen. Der [Zeitschritt](help://glossary#time-step) ist der häufigste Abstand
zwischen den Zeilen.

## Zeiten {#times}

Zeiten mit Zeitverschiebung (`2026-06-01T10:00:00+02:00`) brauchen keine
`time_zone`. Zeiten ohne Zeitverschiebung brauchen die `time_zone`, in der
die Uhr des Loggers läuft. Logger bleiben oft das ganze Jahr auf
Winterzeit: Nimm dann `Etc/GMT-1` für UTC+1 ohne Sommerzeit (in diesen
Namen ist das Vorzeichen umgekehrt).

fencelens speichert jede Zeit am *Ende* ihres Intervalls, eine
Regensumme von 10:00 bis 10:10 also bei 10:10. Schreibt der Logger den
Anfang des Intervalls, setze `"time_label": "start"`; die Zeiten werden
dann um einen Schritt verschoben. Die Vorlage wird mit dem Wetter
gespeichert, damit später nachvollziehbar ist, welche Einheiten und
welche Uhrzeitzone verwendet wurden.
