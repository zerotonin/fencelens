# Open-Meteo (ERA5-Reanalyse)

Stündliches Wetter für jeden Ort der Erde aus der ERA5-Reanalyse,
bereitgestellt von Open-Meteo (CC BY 4.0, frei für nicht-kommerzielle
Nutzung). Nützlich außerhalb Deutschlands oder wo keine Station in der
Nähe ist.

Im Import-Assistenten: *Open-Meteo (ERA5), online* auf der [Wetterseite](help://import#weather).

Kommandozeile: `fencelens-weather open-meteo --project studie.fencelens --site Hof --online`

## Was gesendet wird {#privacy}

Der Mittelpunkt des Standorts, auf 0,1° (etwa 10 km) gerundet, und die
Daten des Untersuchungszeitraums. Sonst wird nichts über den Standort
gesendet. Frag die Dateneigentümer, bevor Du diese Quelle für Standorte
verwendest, deren Lage vertraulich ist.

## Größen und Einheiten {#variables}

Lufttemperatur (°C), relative Luftfeuchte (%), Windgeschwindigkeit (m/s),
Globalstrahlung (W/m²), Niederschlag (mm je Stunde), Luftdruck am Boden
(hPa) und Sonnenscheindauer (min je Stunde). Die Zeiten sind UTC.
Reanalysewerte sind Modellschätzungen für eine Gitterzelle von etwa
30 km, keine Messungen.
