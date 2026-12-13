# Monil-Exporte

Ein Monil-Export besteht aus drei CSV-Dateien je Standort. fencelens
braucht alle drei und erkennt sie an den Spaltennamen, nicht an den
Dateinamen.

| Datei | Spalten | Inhalt |
|---|---|---|
| GNSS | `time`, `device_id`, `short_id`, `last_latitude_deg`, `last_longitude_deg` | Positionen, alle 1 bis 20 min |
| Ereignisse | `Short ID`, `Time`, `Event Type`, `Fence Name`, `Latitude (deg)`, `Longitude (deg)` | [Tonsignale](help://glossary#sound-cue), [Impulse](help://glossary#pulse) und Ausbrüche |
| Zäune | `fence_id`, `name`, `type`, `point_seq`, `longitude`, `latitude`, `timestamp` | Virtuelle Zäune, eine Zeile je Eckpunkt |

## Was fencelens daraus macht {#handling}

- Das Tier ist die `short_id` des Halsbands, als Text gespeichert, damit
  führende Nullen erhalten bleiben (`002889`).
- Monils `epulse` wird zu *Impuls*; `sound` und `escape` behalten ihre
  Bedeutung (Tonsignal, Ausbruch).
- Leerzeichen am Ende von Zaunnamen werden entfernt, damit `Weide 3 ` und
  `Weide 3` derselbe Zaun sind.
- Jede `fence_id` ist eine Version eines Zauns. Sie hat eine Grenze und bis
  zu zwei [Ausschlusszonen](help://glossary#exclusion-zone) (`exclusion_zone_1`, `exclusion_zone_2`).
- Alle Zeiten werden in UTC gespeichert.

## Offene Fragen {#open-questions}

- Was `timestamp` in der Zaundatei bedeutet (angelegt, an die Halsbänder
  gesendet oder aktiviert), hat Monil noch nicht bestätigt.
- Ob `last_latitude_deg` eine neue Messung ist oder die letzte bekannte
  Position wiederholt, ist noch nicht bestätigt.

Bis dahin listet der Importbericht Zaunnamen, die für mehrere Versionen
verwendet wurden, denn ein Ereignis nennt den Zaun, nicht die Version.
