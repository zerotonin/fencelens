# Zaunverlauf und Ausbruchsepisoden

Kommandozeile: `fencelens-derive --project study.fencelens` leitet für
jeden Standort den Zaunverlauf, die [Ausbruchsepisoden](help://glossary#escape-episode) und die
[Tageswerte](measures/daily.md) ab und speichert sie in der Projektdatei.
`--csv results` schreibt sie zusätzlich als CSV-Dateien; `fencelens-report`
zeigt den Bericht später wieder an.

## Welcher Zaun wann aktiv war {#timeline}

Die Herstellerdateien sagen, wann jede Zaunversion gespeichert wurde und
von welchem Zaun jedes Zaunereignis kam, aber nicht, wann ein Zaun an die
Halsbänder geschickt wurde. Der Zaunverlauf folgt deshalb den Ereignissen:

- Ein **Lauf** ist eine Folge von Ereignissen, die einen Zaun nennen. Ein
  Zaun kann später als neuer Lauf zurückkommen.
- Halsbänder übernehmen einen neuen Zaun beim nächsten Abgleich; bis zu
  2 h melden manche noch den alten. Diese späten Ereignisse lassen die
  beiden Läufe **überlappen**; die Überlappung ist der Wechsel.
- Ohne Überlappung hat der neue Zaun zwischen dem letzten Ereignis des
  alten und dem ersten des neuen übernommen. Eine in dieser Lücke
  gespeicherte Version des neuen Zauns grenzt den Wechsel ein: Bis zur
  ersten Speicherung des neuen Zauns gilt der alte.
- Vor dem ersten Ereignis ist der Zaun **unbekannt**. Nach dem letzten
  Ereignis gilt der letzte Zaun noch 3 Tage, danach ist er unbekannt:
  Nichts Späteres zeigt, dass er noch in Gebrauch war.
- Innerhalb eines Abschnitts mit bekanntem Zaun gilt die zuletzt davor
  gespeicherte **Version**. Eine Version, die während der Nutzung
  gespeichert wurde, beginnt einen neuen Abschnitt.

Jeder Abschnitt ist *bekannt* (ein Zaun), *Wechsel* (mit den Zäunen, die
in Frage kommen) oder *unbekannt*.

## Was Du laut Bericht prüfen solltest {#findings}

| Hinweis | Bedeutung |
|---|---|
| Zeiträume ohne bekannten Zaun, länger als 12 h | Ein Wechsel oder Beginn, den die Daten nicht datieren. Positionen darin zählen für keinen Zaun. Frag den Betrieb, welcher Zaun aktiv war. |
| Kein Zaunereignis seit mehr als 3 Tagen | Der Zaun ist nur als unverändert angenommen; eine ruhige Herde und ein entfernter Zaun sehen gleich aus. |
| Ereignisse vor der ersten gespeicherten Version | Die Versionszeit ist die letzte Änderung, nicht das erste Senden; für die Zeit davor gilt die früheste Version. |
| Zäune, die kein Ereignis nennt | Geplante oder Testzäune, oder ein Zaun ganz ohne Signal. |
| Zäune ohne gespeichertes Polygon | Ereignisse nennen den Zaun, aber der Export enthält kein Polygon dafür: Positionen darunter sind weder innen noch außen, Ausbruchsepisoden lassen sich nicht finden. |
| Zaunversionen ohne brauchbare Grenze | Die Version wird ausgelassen; Positionen darunter bekommen keinen Ort. |
| Abschnitte, in denen weniger als 50 % der Positionen innen liegen | Ein falsches Polygon (andere Weide, Ecken vertauscht) oder ein Zaun, der nicht mehr in Gebrauch war, den der Zaunverlauf aber noch hält. Prüfe das, bevor Du die Anteile außen in diesem Abschnitt verwendest. |

## Innen, außen, Ausschlusszone {#positions}

Jede Position wird mit der Zaunversion verglichen, die zu ihrer Zeit
aktiv war: innerhalb einer Grenze und außerhalb jeder [Ausschlusszone](help://glossary#exclusion-zone) ist
*innen*, alles andere *außen* oder *in einer Ausschlusszone*. Eine Version
kann mehrere Grenzen haben (getrennte Weiden). Der Abstand zur
nächsten Zaunlinie wird als Tiefe gespeichert: positiv in einem
verbotenen Bereich, negativ innen. Positionen in einem Wechsel oder
unbekannten Abschnitt bekommen keinen Ort.

## Ausbruchsepisoden {#escapes}

Eine Ausbruchsepisode ist eine Folge von mindestens zwei Positionen in
einem verbotenen Bereich, die mindestens 10 m tief reicht, mehr als der
übliche GNSS-Fehler; eine einzelne Position außen ist ein GNSS-Sprung.
Sie endet an einer Position innen, beim Wechsel der Zaunversion oder an
einer Lücke von mehr als 60 min. Sie zählt nur, wenn die Position direkt
davor, unter derselben Zaunversion, innen lag: Ein Tier, das
schon außen steht, wenn ein Zaun beginnt (eine Herde wird umgetrieben),
wurde nicht beim Ausbrechen gesehen.

Halsbänder melden auch eigene Ausbrüche (die Zaunereignisse *Ausbruch*).
Die beiden Maße unterscheiden sich: Das Halsband entscheidet nach eigenen
Regeln, die Episoden kommen allein aus den Positionen und funktionieren
für jeden Hersteller gleich.
