# fencelens help

fencelens imports virtual-fencing collar data, checks it and shows it in a
dashboard. This version contains the program frame: menus, the language
switch and this help. Data can already be imported on the command line
(`fencelens-import`), weather and space weather too (`fencelens-weather`,
`fencelens-spaceweather`), and daily measures derived (`fencelens-derive`);
the import wizard and the dashboard follow.

## Using the help {#using-help}

- Hold the mouse over a button or menu entry to see a short tooltip.
- Press **Shift+F1** (or *Help → What's this?*) and click an element to
  see a longer explanation with a link into this help.
- Press **F1** (**Cmd+?** on macOS) to open this panel. **Back**, **Forward** and **Home** at
  the top of the panel move between pages; blue links are clickable.

## Importing data {#importing}

fencelens reads the exports of these virtual-fencing systems:

<!-- pages: vendors -->

## Weather and space weather {#weather}

Each site gets weather from one or more sources; one of them is the
*primary* source used in analyses. Space weather (geomagnetic activity)
is one series for the whole project. Nothing is fetched from the internet
unless you ask for it (`--online`); without it fencelens says what it
would send.

<!-- pages: weather -->

## Fence timeline and daily measures {#measures}

`fencelens-derive` works out which fence was active when, finds escape
episodes in the positions and builds one row per animal and day, with
weather and space weather. The report names stretches nobody can date.

<!-- pages: measures -->

## Languages {#languages}

fencelens runs in English and German. On first start it follows the
language of your system. Change it under *Settings → Language*; fencelens
remembers the choice.

## Keyboard shortcuts {#keyboard}

| Key | Action |
|---|---|
| F1 (Cmd+? on macOS) | Open the help |
| Shift+F1 | What's this? |
| Ctrl+Q (Cmd+Q on macOS) | Quit |
