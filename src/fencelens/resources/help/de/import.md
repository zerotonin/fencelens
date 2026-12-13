# Import-Assistent

*Datei → Daten importieren…* importiert die Exportdateien eines Standorts
in eine Projektdatei und leitet seine Kennwerte ab. Das
Kommandozeilenwerkzeug `fencelens-import` macht dasselbe für Stapelarbeit.

## Projektdatei {#project}

Wähle eine vorhandene Projektdatei oder tippe den Namen einer neuen;
fehlt `.fencelens`, wird es angehängt. Eine neue Datei entsteht erst, wenn
der Import gelingt. Solange *Weiter* ausgegraut ist, sagt die Seite, was
fehlt (ein Name, ein vorhandener Ordner).

## Standort {#site}

Gib dem Standort einen kurzen, im Projekt eindeutigen Namen und seine
Zeitzone (zum Beispiel `Europe/Berlin`). Tage und Ortszeiten folgen überall
dieser Zone, einschließlich der Zeitumstellungen; gespeichert wird immer
UTC.

## Dateien {#files}

Füge alle Exportdateien des Standorts hinzu. fencelens erkennt die
unterstützten Hersteller an ihren Spalten und sagt, welchen es gefunden
hat. Passt kein Hersteller, sagt der Assistent warum; für CSV-Dateien mit
anderem Aufbau wähle eine Spaltenzuordnung ([wie man sie
schreibt](vendors/generic_csv.md)).

## Den Import starten {#run}

*Importieren* auf der Dateiseite startet den Lauf; von hier gibt es kein
Zurück, damit ein Standort nie zweimal importiert wird, und solange der
Lauf dauert, bewirken *Abbrechen*, Esc und das Schließen des Fensters
nichts. Der Import liest und prüft die Dateien,
schreibt den Standort in die Projektdatei und leitet Zaunzeitleiste und
Tageswerte ab. Beide Berichte werden gezeigt: Sie nennen, was entfernt
wurde (Doppelte, unmögliche Werte) und was einen Blick braucht.

- Schlägt Lesen oder Speichern fehl, kommt nichts ins Projekt (eine neue
  Projektdatei wird wieder entfernt). Schließe den Assistenten und starte
  ihn mit anderen Dateien oder einem anderen Standortnamen neu.
- Schlägt nur das Ableiten fehl, bleibt der Standort gespeichert und der
  Bericht sagt, warum. Wählst Du den Standort im Dashboard, bietet
  fencelens das Ableiten erneut an.

*Fertigstellen* öffnet den neuen Standort im Dashboard.
