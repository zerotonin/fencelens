# Deutscher Wetterdienst (DWD)

Zehnminutenwerte aus dem Stationsnetz des DWD (DWD Open Data, CC BY 4.0,
„Quelle: Deutscher Wetterdienst“).

Im Import-Assistenten: *Deutscher Wetterdienst (DWD), online* auf der [Wetterseite](help://import#weather).

Kommandozeile: `fencelens-weather dwd --project studie.fencelens --site Hilltop --online`

## Was gesendet wird {#privacy}

fencelens lädt die vollständigen Stationslisten und wählt die Station auf
Deinem Rechner. Die danach geladenen Dateien nennen nur die
Stationskennung; nichts über die Lage des Standorts verlässt Deinen
Rechner.

## Welche Station {#station}

Verwendet wird die nächstgelegene Station, die im Untersuchungszeitraum
die Lufttemperatur misst. Andere Größen (Wind, Niederschlag, Strahlung,
Sonnenschein) kommen von derselben Station, wenn sie sie misst. Sonst
bleiben sie leer, und der Bericht nennt die nächste Station, die sie
misst. Diese Station kannst Du mit `--station` als zweite Quelle
hinzufügen, zum Beispiel `--station 00433`.

Eine Station, die mehr als 30 km entfernt ist, wird gemeldet, weil ihr
Wetter vom Wetter am Standort abweichen kann.

## Größen und Einheiten {#variables}

| Größe | DWD-Spalte | Einheit in fencelens |
|---|---|---|
| Lufttemperatur | `TT_10` | °C |
| Relative Luftfeuchte | `RF_10` | % |
| Luftdruck (Stationshöhe) | `PP_10` | hPa |
| Windgeschwindigkeit | `FF_10` | m/s |
| Niederschlag | `RWS_10` | mm je 10 min |
| Globalstrahlung | `GS_10` | W/m² (aus J/cm² je 10 min) |
| Sonnenscheindauer | `SD_10` | min je 10 min (aus Stunden) |

Die Zeiten sind UTC; vor 2000 verwendete der DWD MEZ (UTC+1), was
fencelens umrechnet. Summen und Mittel gehören zu den zehn Minuten, die
zur angezeigten Zeit enden. Geprüfte historische Dateien haben Vorrang
vor aktuellen.
