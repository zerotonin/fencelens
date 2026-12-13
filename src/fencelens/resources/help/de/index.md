# Hilfe zu fencelens

fencelens liest Daten von Halsbändern für virtuelle Zäune ein, prüft sie
und zeigt sie in einem Dashboard. Importiere einen Standort mit *Datei →
Daten importieren…* ([Import-Assistent](import.md)) und spiele ihn im
[Dashboard](dashboard.md) ab. Wetter und Weltraumwetter kommen über die
Kommandozeile dazu (`fencelens-weather`, `fencelens-spaceweather`); jeder
Schritt hat auch ein Kommandozeilenwerkzeug für Stapelarbeit
(`fencelens-import`, `fencelens-derive`).

Neu bei fencelens? Beginne mit [Erste Schritte](getting_started.md); dort
öffnest Du auch ein Demoprojekt mit erfundenen Daten.

## Dashboard {#dashboard}

Das [Dashboard](dashboard.md) zeigt einen Standort: die Herde auf der Karte
zum gerade aktiven Zaun, Felder für Zeit, Zaun, Tier, Wetter und
Weltraumwetter und die ganze Aufzeichnung als Zeitleiste.

## Die Hilfe benutzen {#using-help}

- Halte die Maus über eine Schaltfläche oder einen Menüeintrag, um einen
  kurzen Tooltip zu sehen.
- Drücke **Umschalt+F1** (oder *Hilfe → Was ist das?*) und klicke auf ein
  Element, um eine ausführliche Erklärung mit einem Link in diese Hilfe zu
  sehen.
- **F1** (**Cmd+?** unter macOS) öffnet diese Hilfe. Mit **Zurück**, **Vor** und **Start** oben in
  der Hilfe wechselst Du zwischen den Seiten; blaue Links sind anklickbar.
- Gib Wörter in das Suchfeld oben ein und drücke die **Eingabetaste**: die
  Hilfe listet jeden Abschnitt, der alle enthält. **Zurück** führt zur
  Seite, die Du gerade gelesen hast.

## Daten einlesen {#importing}

fencelens liest die Exporte dieser Systeme für virtuelle Zäune:

<!-- pages: vendors -->

## Wetter und Weltraumwetter {#weather}

Jeder Standort bekommt Wetter aus einer oder mehreren Quellen; eine davon
ist die *Hauptquelle*, die in Auswertungen verwendet wird.
Weltraumwetter (geomagnetische Aktivität) ist eine Zeitreihe für das ganze
Projekt. Aus dem Internet wird nur geladen, wenn Du im
[Import-Assistenten](help://import#weather) eine Online-Quelle wählst
(er sagt, was gesendet wird) oder auf der Kommandozeile `--online`
angibst.

<!-- pages: weather -->

## Zaunverlauf und Tageswerte {#measures}

`fencelens-derive` ermittelt, welcher Zaun wann aktiv war, findet
[Ausbruchsepisoden](help://glossary#escape-episode) in den Positionen und baut eine Zeile pro Tier und Tag,
mit Wetter und Weltraumwetter. Der Bericht nennt Zeiträume, die sich
nicht datieren lassen.

<!-- pages: measures -->

## Glossar {#glossary}

Das [Glossar](help://glossary) erklärt die Begriffe, die fencelens
verwendet. Hilfeseiten verlinken einen Begriff
dorthin, wenn sie ihn zum ersten Mal verwenden.

## Sprachen {#languages}

fencelens gibt es auf Deutsch und Englisch. Beim ersten Start richtet es
sich nach der Sprache Deines Systems. Unter *Einstellungen → Sprache*
kannst Du sie ändern; fencelens merkt sich die Auswahl.

## Tastenkürzel {#keyboard}

| Taste | Aktion |
|---|---|
| F1 (Cmd+? unter macOS) | Hilfe öffnen |
| Umschalt+F1 | Was ist das? |
| Strg+O | Projekt öffnen |
| Strg+I | Daten importieren |
| Strg+E | Ansicht exportieren |
| Leertaste | Abspielen oder anhalten |
| Pfeil links / Pfeil rechts | Ein [Zeitschritt](help://glossary#time-step) zurück oder vor |
| Strg+Pfeil links / Strg+Pfeil rechts | Voriges oder nächstes Signal |
| Pos1 | Ganzen Standort zeigen |
| Strg+Q (Cmd+Q unter macOS) | Beenden |
