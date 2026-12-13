# eShepherd-Daten, zusammengeführt vom ATB

Das ATB (Leibniz-Institut für Agrartechnik und Bioökonomie) führt die
eShepherd-Halsbanddaten eines Versuchs in einer CSV-Datei zusammen, mit
einer Zeile je Tier und Minute. fencelens liest die folgenden Spalten und
erkennt die Datei an ihnen; alle anderen Spalten bleiben außen vor.

| Spalte | Inhalt |
|---|---|
| `Unix_Timestamp` | Zeit in UTC |
| `LOM_X` | Ohrmarkennummer; das Tier |
| `Neckband_Number` | Halsbandnummer |
| `GNSS_Latitude`, `GNSS_Longitude` | Position |
| `Audio_Stimulus_Distinctive`, `Pulse_Stimulus_Distinctive` | [Tonsignale](help://glossary#sound-cue) und [Stromimpulse](help://glossary#pulse) in dieser Minute |
| `eShepherd parcel activation` | Name der aktiven Parzelle |

## Was fencelens daraus macht {#handling}

- Jede Minute mit Signalen wird zu einem Zaunereignis je Art, mit der
  Zahl der Signale in dieser Minute.
- Der Parzellenname wird zum Zaunnamen dieser Ereignisse. Die Datei
  enthält keine Zaunpolygone, daher hat der Import keine Zaunversionen.
- Die lokale Spalte `Time` wird nicht gelesen; `Unix_Timestamp` ist schon
  UTC.
- Eine Minute kann mehrfach vorkommen, etwa wenn in ihr die Parzelle
  wechselte. Ihre Position und ihre Signale zählen dann einmal: Die Kopie
  mit einer echten Position bleibt, Kopien mit anderer Signalzahl werden
  als Widerspruch gemeldet.
- Eine Minute mit mehr als 60 Signalen einer Art wird gemeldet, weil der
  Zähler des Halsbands gesprungen sein kann; sie bleibt erhalten.
- Wetter, Tierregister, Parzellenprotokoll, Zaunabstände, Aktivität und
  die vom ATB abgeleiteten Spalten (etwa `Outside`) werden nicht importiert.

## Offene Fragen {#open-questions}

- Die Parzellenumrisse liegen als eigene Shapefiles vor; sie werden
  zusammen mit der Zaun-Zeitleiste eingelesen.
- Ausbrüche sind in dieser Datei nicht markiert; sie werden aus den
  Positionen und Parzellenumrissen berechnet.
