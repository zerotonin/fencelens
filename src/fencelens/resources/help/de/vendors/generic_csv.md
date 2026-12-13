# CSV-Dateien anderer Systeme

Positionen und Zaunereignisse eines Systems, das fencelens nicht kennt,
lassen sich über eine *Spaltenzuordnung* einlesen: eine kleine JSON-Datei,
die sagt, welche Spalte was enthält. Speichere sie einmal und nutze sie
für jeden Export dieses Systems.

```json
{
  "name": "Hof-Logger",
  "fixes": {
    "columns": {"animal": "Tier", "time": "Zeit", "lat": "Breite", "lon": "Laenge"},
    "time_zone": "Europe/Berlin",
    "time_format": "%d.%m.%Y %H:%M:%S"
  },
  "cue_events": {
    "columns": {"animal": "Tier", "time": "Zeit", "kind": "Signal"},
    "words": {"Ton": "sound", "Strom": "pulse"}
  }
}
```

Kommandozeile: `fencelens-import --mapping logger.json --project studie.fencelens --site Hof *.csv`

## Spalten {#columns}

| Abschnitt | Nötig | Optional |
|---|---|---|
| `fixes` | `animal`, `time`, `lat`, `lon` | `collar_id` |
| `cue_events` | `animal`, `time`, `kind` | `n_cues`, `fence_name`, `lat`, `lon` |

Der Abschnitt `cue_events` ist optional. Seine `words` übersetzen die
Wörter des Systems in `sound` ([Tonsignal](help://glossary#sound-cue)), `pulse` ([Stromimpuls](help://glossary#pulse)) und
`escape` (Ausbruch). Ohne Spalte `n_cues` ist jede Zeile ein Signal;
Zeilen mit der Anzahl 0 sind keine Ereignisse.

Positionen und Zaunereignisse können in zwei Dateien oder in einer stehen.
In einer gemeinsamen Datei sind Zeilen mit leerer Signalspalte nur
Positionen. Hat die Vorlage einen Abschnitt `cue_events`, müssen die
Dateien dessen Spalten enthalten.

## Zeiten {#times}

- Zeiten mit Zeitzonenangabe (`2026-06-01T10:00:00+02:00` oder `…Z`)
  brauchen nichts weiter.
- Zeiten ohne Zeitzonenangabe brauchen `time_zone`, die Zone, in der sie
  aufgeschrieben wurden. Bei der Zeitumstellung im Herbst gibt es eine
  Stunde doppelt. fencelens ordnet diese Zeiten nach den Zeilen jedes
  Tiers in Dateireihenfolge zu: vor dem Zeitsprung zurück sind sie
  Sommerzeit, danach Winterzeit. Zeigen die Zeilen eines Tiers den Sprung
  nicht (etwa ein einzelnes Signal in dieser Stunde), endet der Import mit
  Angabe der Zeile. Zeiten in der im Frühjahr übersprungenen Stunde gibt
  es nicht; auch sie beenden den Import.
- `time_format` ist nur nötig, wenn Zeiten nicht als
  `2026-06-01 10:00:00` geschrieben sind; es nutzt Pythons
  `strptime`-Kürzel (`%d` Tag, `%m` Monat, `%Y` Jahr, `%H` Stunde,
  `%M` Minute, `%S` Sekunde). Für Zeiten mit Zeitzonenangabe in anderer
  Schreibweise `%z` aufnehmen und `time_zone` weglassen.
