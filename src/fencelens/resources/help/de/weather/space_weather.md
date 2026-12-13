# Weltraumwetter (GFZ Potsdam)

Geomagnetische Aktivität für den ganzen Untersuchungszeitraum, eine
Zeitreihe für alle Standorte: die halbstündlichen Indizes [Hp30](help://glossary#hp30) und ap30
und der dreistündliche [Kp](help://glossary#kp) des GFZ Helmholtz-Zentrums für Geoforschung
(CC BY 4.0; Kp: Matzka et al. 2021, Hp30 und ap30: Yamazaki et al. 2022).

Im Import-Assistenten: *GFZ Potsdam, online* oder *GFZ-Dateien oder eine CSV* auf der [Weltraumwetterseite](help://import#space-weather).

Kommandozeile: `fencelens-spaceweather gfz --project studie.fencelens --online`

## Was gesendet wird {#privacy}

Nur der erste und der letzte Tag des Untersuchungszeitraums.

## Dateien {#files}

Ohne Internet liest fencelens die Indizes aus Dateien:

- GFZ-JSON-Dateien, wie der Webdienst sie liefert, je eine für Hp30, ap30
  und Kp: `fencelens-spaceweather file --project studie.fencelens gfz_*.json`
- eine CSV-Datei mit den Spalten `time` (mit Zeitverschiebung, z. B.
  `2024-07-25T00:00:00Z`) und `hp30`, wenn bekannt auch `ap30` und `kp`.

Kp gilt im Halbstundenraster für seine drei Stunden. Fehlende Werte (`-1`
in GFZ-Dateien) bleiben leer.
