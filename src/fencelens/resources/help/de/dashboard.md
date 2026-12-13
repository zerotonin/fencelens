# Dashboard

Das Dashboard spielt einen Standort in der Zeit ab: die Herde auf der
Karte, den in diesem Moment aktiven Zaun, die Felder rechts und darunter
die ganze Aufzeichnung als Zeitleiste.

![Das Dashboard mit dem Demoprojekt: ein Tier außerhalb des Zauns](images/overview.png)

## Ein Projekt öffnen {#opening}

*Datei → Projekt öffnen…* öffnet eine Projektdatei (`.fencelens`). Ihre
Standorte stehen in der Standortauswahl über dem Dashboard. Einen Standort
zu laden dauert einige Sekunden. Sind seine Kennwerte noch nicht
abgeleitet, fragt fencelens vorher: Das Ableiten bestimmt Zaunzeitleiste und
Tageswerte und speichert sie in der Projektdatei (wie `fencelens-derive`).

## Abspielen {#playback}

| Bedienelement | Taste | Wirkung |
|---|---|---|
| Abspielen | Leertaste | Abspielen oder anhalten |
| Schritt zurück / vor | Pfeil links / rechts | Ein [Zeitschritt](help://glossary#time-step) |
| Voriges / nächstes Signal | Strg+Pfeil links / rechts | Zum vorigen oder nächsten Signal eines beliebigen Tiers |
| Ganzer Standort | Pos1 | Alle Orte zeigen, an denen ein Tier war, und die ganze Aufzeichnung |

Ein *Zeitschritt* ist der übliche Abstand zwischen den Positionen des
Standorts (oft 1 oder 2 Minuten). Jedes Tier steht an seiner letzten
Position: aus diesem Schritt oder bis zu 30 Minuten aus einem früheren
Schritt gehalten, dann blass gezeichnet und mit seinem Alter in Feld und
Tabelle. Nach 30 Minuten ohne Position verschwindet das Tier von der Karte,
bis es wieder eine sendet. Das Tempo ist in Standortminuten pro Sekunde
angegeben. Die Uhr zeigt die Ortszeit des Standorts, das Kürzel der
Zeitzone (zum Beispiel MESZ) steht daneben; tippe eine Zeit, um dorthin zu springen. Der Schieber
reicht über die ganze Aufzeichnung.

## Karte {#map}

Jeder Punkt ist ein Tier, gefärbt danach, wo es zum gerade aktiven Zaun
steht:

| Farbe | Ort |
|---|---|
| Blaugrün | innerhalb des Zauns |
| Zinnoberrot | außerhalb des Zauns |
| Rötliches Purpur | in einer [Ausschlusszone](help://glossary#exclusion-zone) |
| Grau | kein bekannter Zaun (Wechsel oder unbekannter Zeitraum) |
| blass | eine aus einem früheren Schritt gehaltene Position (bis 30 Minuten alt) |

Die blaue Linie ist die Grenze der aktiven Zaunversion; gestrichelte
rötlich-purpurne Flächen sind ihre Ausschlusszonen. Wechselt der Zaun während
der Wiedergabe, zeigt die Karte die neue Version. Das schwarze Kreuz ist
die Herdenmitte, der orange Ring das gewählte Tier. Die blassgrauen
Quadrate zeigen alle Orte, an denen je ein Tier war. Klick einen Punkt, um
das Tier zu wählen; mit dem Mausrad zoomst Du, durch Ziehen verschiebst
Du die Karte.

## Felder {#panels}

- **Zeit und Herde**: Ortszeit und UTC, Versuchstag, wie viele Tiere in
  diesem Schritt eine Position gesendet haben und wie viele gezeigt werden
  (gehaltene Positionen eingeschlossen), der mittlere Abstand der gezeigten
  zur Herdenmitte, GNSS-Genauigkeit.
- **Zaun**: der [Zaunzeitraum](help://glossary#fence-period) jetzt: eindeutig, Wechsel oder unbekannt, mit
  Beginn und Ende ([wie Zeiträume bestimmt werden](measures/fence_timeline.md)).
- **Gewähltes Tier**: Ort, Tiefe (Abstand zur Zaunlinie; positiv in einem
  verbotenen Bereich), Abstand zur Herdenmitte, Signale heute (seit
  Mitternacht Ortszeit) und bisher, und die [Erfolgsquote](help://glossary#success-ratio).
- **Herde**: eine Zeile je Tier; klick eine Überschrift zum Sortieren, eine
  Zeile zum Wählen.
- **Wetter** und **Weltraumwetter**: die Werte der aktuellen Stunde. Diese
  Felder sind ausgeblendet, wenn der Standort kein Wetter oder das Projekt
  kein Weltraumwetter hat.

## Zeitleiste {#timeline}

Die Grafiken zeigen je Stunde:

- **Signale:** Töne, [Impulse](help://glossary#pulse) und Ausbruchsereignisse der ganzen Herde.
- **Positionen:** die empfangenen Positionen als Anteil der erwarteten,
  also jedes Tier des Standorts mit einer Position je Zeitschritt. Ein
  Einbruch heißt, dass Halsbänder still waren (Akku leer, kein GNSS-Fix,
  außer Funkreichweite); ein Tier, das später kam oder früher ging, senkt
  ihn ebenfalls.
- **Anteil außerhalb:** von den Positionen mit bekanntem Zaun der Anteil
  außerhalb der Grenze oder in einer Ausschlusszone, gezählt wie in der
  Tagestabelle. Die Achse passt sich den Werten an, lies also die Zahlen.
- **Laufstrecke:** Meter je Tier und Stunde, gemittelt über die Tiere, die
  in der Stunde eine Position gesendet haben. Schritte über eine Lücke von
  mehr als einer Stunde oder schneller, als ein Tier läuft (GNSS-Sprünge),
  zählen null, wie in der Tagestabelle; die Stunden eines Tages ergeben
  seine Strecke dort.
- **Wetter:** Lufttemperatur und [THI](help://glossary#thi). **[Hp30](help://glossary#hp30):** der höchste Wert der
  Stunde, die Sturmschwelle gepunktet.

Welche Grafiken zu sehen sind, wählst Du unter *Ansicht →
Grafiken der Zeitleiste*; die Wahl gilt für jeden Standort. Grafiken ohne
Daten fehlen und sind im Menü grau. Die Zeitachse zeigt die Ortszeit des
Standorts samt Sommerzeit (ihre Zone steht unter der Achse).
Schattierungen markieren Zeiten, in denen der Zaun nicht sicher bekannt ist
(gelb), ein geomagnetischer Sturm die GNSS-Genauigkeit verringert (purpur)
und kein Tier über eine Stunde lang eine Position gesendet hat (grau).

Klick irgendwo in eine Grafik oder zieh die schwarze Linie, um Karte und
Tafeln auf diese Zeit zu stellen. Mit dem Mausrad zoomst Du in der Zeit,
durch Ziehen verschiebst Du sie; *Ganzer Standort* (Pos1) zeigt wieder die
ganze Aufzeichnung. Zieh den Balken zwischen Karte und Zeitleiste, um den
Grafiken mehr Platz zu geben; sind mehr Grafiken gewählt, als hineinpassen,
zeigt die Bildlaufleiste der Zeitleiste den Rest.

## Kartenhintergrund {#background}

*Ansicht → Kartenhintergrund von OpenStreetMap* zeichnet Kartenkacheln
unter die Positionen. Er ist von Anfang an eingeschaltet. Beim Laden
erfährt der OpenStreetMap-Server, wo ein Standort liegt: Jede Anfrage
sendet die IP-Adresse Deines Rechners (wie jede Webanfrage), die
Kachelnummern sowie Programmname und Version, sonst nichts. Die
Statusleiste sagt das jedes Mal, wenn Kacheln geladen werden. Je Standort
werden höchstens 64 Kacheln geladen; große Standorte bekommen eine gröbere
Karte. Kacheln bleiben auf diesem Rechner und werden wieder benutzt.
Schalte den Hintergrund aus, wenn die Lage eines Standorts Deinen Rechner
nicht verlassen darf: Solange er aus ist, wird nichts geladen, und die Wahl
bleibt gespeichert. Die Karte nennt „© OpenStreetMap contributors“, wie es
die Lizenz der Kacheln verlangt.

## Export {#export}

*Datei → Ansicht exportieren…* schreibt sechs Dateien neben den gewählten
Namen: `<Name>_map.png`, `.svg` und `.csv` (die Herde zur aktuellen Zeit,
Positionen in Grad, Zeiten in UTC) und `<Name>_timeline.png`, `.svg` und
`.csv` (die Stundenreihen). Text in SVG bleibt in Inkscape bearbeitbar.
Lässt sich eine Datei nicht schreiben (schreibgeschützter Ordner, voller
Datenträger), sagt fencelens das, und nichts wird als geschrieben
gemeldet.
