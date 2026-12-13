# Glossar

Die Begriffe, die fencelens verwendet, alphabetisch. Hilfeseiten und die
Erklärungen hinter Umschalt+F1 verlinken hierher, wenn sie einen Begriff
zum ersten Mal nennen.

## Ausbruchsepisode {#escape-episode}

Eine Folge von mindestens zwei Positionen in einer verbotenen Fläche
(außerhalb des aktiven Zauns oder in einer Ausschlusszone), die mindestens
10 m tief reicht, mehr als der übliche GNSS-Fehler. Sie endet an einer
Position innen, bei einem Wechsel der Zaunversion oder an einer Lücke von
mehr als 60 min und zählt nur, wenn das Tier kurz vorher innen war.
fencelens findet Episoden allein aus den Positionen, sie funktionieren
also für jeden Hersteller gleich; die *Ausbruch*-Ereignisse in den
Herstellerdateien sind das eigene Urteil des Halsbands
([Einzelheiten](measures/fence_timeline.md#escapes)).

## Ausschlusszone {#exclusion-zone}

Eine Fläche innerhalb eines virtuellen Zauns, die die Tiere nicht betreten
sollen, etwa ein Teich, eine Baumgruppe oder ein Feldversuch. Positionen
darin zählen als verboten, wie Positionen außerhalb des Zauns.

## Erfolgsquote {#success-ratio}

(Tonsignale − Impulse) / Tonsignale: der Anteil der Tonsignale, bei denen
das Tier ohne Impuls umkehrte. Leer für einen Tiertag ohne Tonsignal.

## Hp30 {#hp30}

Ein planetarer Index der geomagnetischen Aktivität für jede halbe Stunde,
vom GFZ Helmholtz-Zentrum für Geoforschung; nach oben offen, wie Kp auf
einem feineren Zeitraster. Ab Hp30 6 kann ein geomagnetischer Sturm
GNSS-Positionen ungenauer machen, deshalb markiert fencelens diese
Stunden.

## Impuls {#pulse}
<!-- also: Stromimpuls -->

Der milde elektrische Reiz, den ein Halsband gibt, wenn das Tier nach dem
Tonsignal weiterläuft. Gezählt aus den Ereignisdaten des Halsbands.

## Kp {#kp}

Der planetare geomagnetische Index für jeweils drei Stunden, von 0
(ruhig) bis 9 (extremer Sturm), vom GFZ. fencelens zeigt ihn neben Hp30
zum Vergleich mit älteren Studien.

## THI {#thi}
<!-- also: Temperatur-Feuchte-Index -->

Der Temperatur-Feuchte-Index, ein Maß für die Wärmebelastung von Rindern
aus Lufttemperatur und relativer Luftfeuchte (NRC 1971). Der *angepasste*
THI berücksichtigt zusätzlich Wind und Sonneneinstrahlung (Mader 2006) und
braucht beides.

## Tonsignal {#sound-cue}

Der Ton, den ein Halsband spielt, wenn das Tier die virtuelle Zaunlinie
erreicht. Kehrt das Tier um, folgt kein Impuls. Gezählt aus den
Ereignisdaten des Halsbands.

## Zaunzeitraum {#fence-period}
<!-- also: Zaunabschnitt -->

Ein Zeitraum mit einer Antwort auf „welcher Zaun war aktiv“: *eindeutig*
(ein Zaun, den die Halsbandereignisse nennen), *Wechsel* (die Herde ist
auf einen neuen Zaun umgezogen und Halsbänder melden noch den alten) oder
*unbekannt* (kein Ereignis zeigt ihn). Positionen in einem Wechsel oder
unbekannten Zeitraum sind weder innen noch außen
([wie Zeiträume bestimmt werden](measures/fence_timeline.md#timeline)).

## Zeitschritt {#time-step}
<!-- also: Positionsabstand -->

Der übliche Abstand zwischen zwei Positionen eines Halsbands an einem
Standort, zum Beispiel 1 oder 2 Minuten. Die Wiedergabe bewegt die Herde
jeweils um einen Zeitschritt.
