# fencelens help

fencelens imports virtual-fencing collar data, checks it and shows it in a
dashboard. Import a site with *File → Import data…* ([import
wizard](import.md)) and play it back in the [dashboard](dashboard.md).
Weather and space weather are added on the command line
(`fencelens-weather`, `fencelens-spaceweather`); every step also has a
command-line tool for batch work (`fencelens-import`, `fencelens-derive`).

New to fencelens? Start with [Getting started](getting_started.md), which
also opens a demo project with made-up data.

## Dashboard {#dashboard}

The [dashboard](dashboard.md) shows one site at a time: the herd on the
map against the fence active at that moment, panels for time, fence,
animal, weather and space weather, and the whole recording as a timeline.

## Using the help {#using-help}

- Hold the mouse over a button or menu entry to see a short tooltip.
- Press **Shift+F1** (or *Help → What's this?*) and click an element to
  see a longer explanation with a link into this help.
- Press **F1** (**Cmd+?** on macOS) to open this panel. **Back**, **Forward** and **Home** at
  the top of the panel move between pages; blue links are clickable.
- Type words into the search field at the top and press **Enter**: the
  panel lists every section that contains all of them. **Back** returns
  to the page you were reading.

## Importing data {#importing}

fencelens reads the exports of these virtual-fencing systems:

<!-- pages: vendors -->

## Weather and space weather {#weather}

Each site gets weather from one or more sources; one of them is the
*primary* source used in analyses. Space weather (geomagnetic activity)
is one series for the whole project. Nothing is fetched from the internet
unless you choose an online source in the
[import wizard](help://import#weather), which says what it sends, or add
`--online` on the command line.

<!-- pages: weather -->

## Fence timeline and daily measures {#measures}

`fencelens-derive` works out which fence was active when, finds escape
episodes in the positions and builds one row per animal and day, with
weather and space weather. The report names stretches nobody can date.

<!-- pages: measures -->

## Glossary {#glossary}

The [glossary](help://glossary) explains the terms fencelens uses. Help
pages link a term there the first time they use it.

## Languages {#languages}

fencelens runs in English and German. On first start it follows the
language of your system. Change it under *Settings → Language*; fencelens
remembers the choice.

## Keyboard shortcuts {#keyboard}

| Key | Action |
|---|---|
| F1 (Cmd+? on macOS) | Open the help |
| Shift+F1 | What's this? |
| Ctrl+O | Open a project |
| Ctrl+I | Import data |
| Ctrl+E | Export the view |
| Space | Play or pause |
| Left / Right | One [time step](help://glossary#time-step) back or forward |
| Ctrl+Left / Ctrl+Right | Previous or next cue |
| Home | Show the whole site |
| Ctrl+Q (Cmd+Q on macOS) | Quit |
