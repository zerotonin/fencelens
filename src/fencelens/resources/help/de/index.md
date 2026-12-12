# Hilfe zu fencelens

fencelens liest Daten von Halsbändern für virtuelle Zäune ein, prüft sie
und zeigt sie in einem Dashboard. Diese Version enthält das
Programmgerüst: Menüs, die Sprachwahl und diese Hilfe. Daten lassen sich
schon über die Kommandozeile einlesen (`fencelens-import`), Wetter und
Weltraumwetter ebenso (`fencelens-weather`, `fencelens-spaceweather`), und
Tageswerte ableiten (`fencelens-derive`); der Import-Assistent und das Dashboard folgen.

## Die Hilfe benutzen {#using-help}

- Halte die Maus über eine Schaltfläche oder einen Menüeintrag, um einen
  kurzen Tooltip zu sehen.
- Drücke **Umschalt+F1** (oder *Hilfe → Was ist das?*) und klicke auf ein
  Element, um eine ausführliche Erklärung mit einem Link in diese Hilfe zu
  sehen.
- **F1** (**Cmd+?** unter macOS) öffnet diese Hilfe. Mit **Zurück**, **Vor** und **Start** oben in
  der Hilfe wechselst Du zwischen den Seiten; blaue Links sind anklickbar.

## Daten einlesen {#importing}

fencelens liest die Exporte dieser Systeme für virtuelle Zäune:

<!-- pages: vendors -->

## Wetter und Weltraumwetter {#weather}

Jeder Standort bekommt Wetter aus einer oder mehreren Quellen; eine davon
ist die *Hauptquelle*, die in Auswertungen verwendet wird.
Weltraumwetter (geomagnetische Aktivität) ist eine Zeitreihe für das ganze
Projekt. Aus dem Internet wird nur geladen, wenn Du es verlangst
(`--online`); ohne diese Angabe sagt fencelens, was es senden würde.

<!-- pages: weather -->

## Zaunverlauf und Tageswerte {#measures}

`fencelens-derive` ermittelt, welcher Zaun wann aktiv war, findet
Ausbruchsepisoden in den Positionen und baut eine Zeile pro Tier und Tag,
mit Wetter und Weltraumwetter. Der Bericht nennt Zeiträume, die sich
nicht datieren lassen.

<!-- pages: measures -->

## Sprachen {#languages}

fencelens gibt es auf Deutsch und Englisch. Beim ersten Start richtet es
sich nach der Sprache Deines Systems. Unter *Einstellungen → Sprache*
kannst Du sie ändern; fencelens merkt sich die Auswahl.

## Tastenkürzel {#keyboard}

| Taste | Aktion |
|---|---|
| F1 (Cmd+? unter macOS) | Hilfe öffnen |
| Umschalt+F1 | Was ist das? |
| Strg+Q (Cmd+Q unter macOS) | Beenden |
