# Tageswerte

Eine Zeile pro Tier und Kalendertag (Ortszeit), von seiner ersten bis zu
seiner letzten Position. Die Tage folgen der Zeitzone des Standorts; die
Tage der Zeitumstellung haben deshalb 23 und 25 Stunden. Zeiten im
CSV-Export sind UTC.

## Fehlend ist nicht null {#missing}

An einem Tag ohne jede Position war das Halsband aus oder defekt; Signale,
Ausbrüche und Strecken bleiben dann leer, statt als 0 zu zählen. Die
Spalte `n_fixes` zeigt, wie viele Positionen es gab. Ebenso bleiben
`share_outside` und `escape_episodes` leer an einem Tag, an dem keine
Position eingeordnet werden konnte (kein bekannter Zaun oder Zaun ohne
Polygon).

## Spalten {#columns}

| Spalte | Bedeutung |
|---|---|
| `n_fixes` | Positionen an diesem Tag |
| `fix_coverage` | Anteil der 10-Minuten-Abschnitte des Tages (ab Mitternacht Ortszeit) mit mindestens einer Position |
| `distance_km` | Zurückgelegte Strecke, über Schritte summiert; Schritte über eine Lücke von mehr als 60 min und Schritte schneller als 5 m/s (GNSS-Sprünge) zählen nicht |
| `sound_cues`, `pulses`, `escape_events` | Vom Halsband gezählte Signale |
| `success_ratio` | ([Tonsignale](help://glossary#sound-cue) − [Stromimpulse](help://glossary#pulse)) / Tonsignale: Anteil der Tonsignale, bei denen das Tier umkehrte; leer ohne Tonsignale |
| `share_outside` | Anteil der eingeordneten Positionen in einem verbotenen Bereich |
| `escape_episodes` | An diesem Tag beginnende [Ausbruchsepisoden](help://glossary#escape-episode) ([wie sie gefunden werden](measures/fence_timeline.md#escapes)) |
| `share_fence_unknown` | Anteil der Positionen in einem Wechsel oder unbekannten Abschnitt |
| `fence_names` | An diesem Tag aktive Zäune |
| `air_temp_mean`, `air_temp_max` | Lufttemperatur (°C), für Tage mit Werten in allen Stunden bis auf 4 |
| `thi_mean`, `thi_max` | [Temperatur-Feuchte-Index](help://glossary#thi) (NRC 1971) |
| `thi_adjusted_max` | THI, korrigiert für Wind und Sonnenstrahlung (Mader 2006) |
| `precipitation` | Niederschlag (mm), nur für Tage, an denen jede Stunde gemessen wurde |
| `hp30_max` | Höchster [Hp30-Wert](help://glossary#hp30) des Tages |
| `is_gnss_storm` | 1, wenn Hp30 den Wert 6 erreichte: Positionen sind an diesem Tag womöglich ungenauer |

## Wetter je Größe {#weather}

Das Wetter wird Stunde für Stunde und Größe für Größe zusammengesetzt:
zuerst die Hauptquelle, dann die anderen Quellen nach Entfernung. Eine
nahe Station ohne Strahlung und eine weiter entfernte mit Strahlung
ergeben so den korrigierten THI. Hat keine Quelle eine Größe, sagt der
Bericht das, und die Spalte bleibt leer. Temperatur und Feuchte werden je
Stunde gemittelt; Niederschlag und Sonnenschein nur für vollständige
Stunden summiert. Eine Stunde zählt zu dem Tag, in dem sie beginnt.
Tageswerte für Temperatur und THI brauchen Werte in allen Stunden des
Tages bis auf 4; ein Tag ohne Nachmittag bekommt so kein Maximum statt
eines Vormittagswerts.

Neues oder geändertes Wetter ändert die gespeicherte Tagestabelle nicht:
Führe danach `fencelens-derive` erneut aus.

Weltraumwetter-Werte bezeichnen den Beginn ihrer halben Stunde,
Wetterwerte das Ende ihres [Zeitschritts](help://glossary#time-step); fencelens berücksichtigt beides.
