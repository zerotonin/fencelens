# Import-Assistent

*Datei → Daten importieren…* (Strg+I) oder *Daten importieren…* in einem
Fenster ohne Projekt importiert die Exportdateien der Halsbänder eines
Standorts in eine Projektdatei, fügt auf Wunsch Wetter und Weltraumwetter
hinzu und leitet die Kennwerte des Standorts ab. Er fügt auch einem schon
importierten Standort Wetter hinzu. Die Kommandozeilenwerkzeuge
`fencelens-import`, `fencelens-weather` und `fencelens-spaceweather`
machen dasselbe für Stapelarbeit.

## Projektdatei {#project}

Wähle eine vorhandene Projektdatei oder tippe den Namen einer neuen;
fehlt `.fencelens`, wird es angehängt. Eine neue Datei entsteht erst, wenn
der Import gelingt. Solange *Weiter* ausgegraut ist, sagt die Seite, was
fehlt (ein Name, ein vorhandener Ordner).

## Standort {#site}

**Ein neuer Standort:** Gib ihm einen kurzen, im Projekt eindeutigen Namen
und seine Zeitzone (zum Beispiel `Europe/Berlin`). Tage und Ortszeiten
folgen überall dieser Zone, einschließlich der Zeitumstellungen;
gespeichert wird immer UTC.

**Ein Standort, der schon im Projekt ist:** Wähle ihn aus der Liste. Die
Halsbanddateien werden nicht noch einmal gelesen; der Assistent geht
direkt zu Wetter und Weltraumwetter und leitet am Ende die Kennwerte des
Standorts neu ab. So fügst Du eine zweite Wetterquelle hinzu oder
versuchst es erneut, wenn ein Abruf fehlgeschlagen ist.

## Halsbanddateien {#files}

Füge alle Exportdateien des Standorts hinzu. fencelens erkennt die
unterstützten Hersteller an ihren Spalten und sagt, welchen es gefunden
hat. Passt kein Hersteller, sagt der Assistent warum; für CSV-Dateien mit
anderem Aufbau wähle eine Spaltenzuordnung ([wie man sie
schreibt](vendors/generic_csv.md)).

## Wetter {#weather}

Wähle, woher das Wetter des Standorts kommt:

- **Kein Wetter** fügt nichts hinzu und sendet nichts. Mit dieser Wahl
  beginnt die Seite.
- **Deutscher Wetterdienst (DWD), online** ([Details](weather/dwd.md)):
  die nächste Station, die den Untersuchungszeitraum abdeckt, oder die
  Station, deren Kennung Du eingibst.
- **Open-Meteo (ERA5), online** ([Details](weather/open_meteo.md)):
  stündliche Modellwerte für jeden Ort der Erde.
- **Wetterdateien mit Vorlage** ([Details](weather/files.md)): Logger-
  oder andere Dateien; die Vorlage (JSON) sagt, wie sie zu lesen sind. Es
  wird nichts gesendet.

Wählst Du eine Online-Quelle, sagt die Seite, was sie sendet, bevor etwas
gesendet wird. Hat der Standort schon Wetter, listet die Seite seine
Quellen und bietet an, die neue zur *Hauptquelle* zu machen, die Dashboard
und Tageswerte nutzen.

## Weltraumwetter {#space-weather}

Weltraumwetter ([Hp30](help://glossary#hp30), ap30 und
[Kp](help://glossary#kp)) gilt für das ganze Projekt; die Seite sagt,
welchen Zeitraum das Projekt schon hat. Wähle **GFZ Potsdam, online** für
den Zeitraum dieses Standorts, **GFZ-Dateien oder eine CSV**, die Du
gespeichert hast ([Details](weather/space_weather.md)), oder nichts.

## Den Import starten {#run}

*Importieren* auf der Weltraumwetterseite startet den Lauf; von hier gibt es kein
Zurück, damit ein Standort nie zweimal importiert wird, und solange der
Lauf dauert, bewirken *Abbrechen*, Esc und das Schließen des Fensters
nichts. Der Lauf liest und prüft die Halsbanddateien und schreibt den
Standort in die Projektdatei, fügt das gewählte Wetter und Weltraumwetter
hinzu und leitet Zaunzeitleiste und Tageswerte ab. Die Berichte nennen,
was entfernt wurde (Doppelte, unmögliche Werte), was an welchen Dienst
gesendet wurde und was einen Blick braucht.

- Schlägt Lesen oder Speichern fehl, kommt nichts ins Projekt (eine neue
  Projektdatei wird wieder entfernt). Schließe den Assistenten und starte
  ihn mit anderen Dateien oder einem anderen Standortnamen neu.
- Schlägt das Abrufen oder Lesen von Wetter oder Weltraumwetter fehl,
  bleibt der Standort gespeichert, der Bericht sagt warum, und die
  Kennwerte werden ohne sie abgeleitet. Starte den Assistenten erneut und
  wähle *Ein Standort, der schon im Projekt ist*, um es noch einmal zu versuchen.
- Schlägt nur das Ableiten fehl, bleibt der Standort gespeichert und der
  Bericht sagt, warum. Wählst Du den Standort im Dashboard, bietet
  fencelens das Ableiten erneut an.

*Fertigstellen* öffnet den neuen Standort im Dashboard.
