# Writing help

The help is Markdown in `src/fencelens/resources/help/<language>/`, one
folder per language (`en`, `de`), shown in the help panel of the desktop
app. Every page, section anchor, glossary term, picture and command link
exists in both languages; the tests compare them, so a gap in one language
fails the gate. Words are not compared: a paragraph missing in one
language is for the reviewer to catch.

This page covers the four things you are likely to add: a page or
section, a glossary term, a picture, and a link that runs a command.

| You add | Files to touch | Checked by |
|---|---|---|
| a page or section | `help/en/<page>.md`, `help/de/<page>.md` | `tests/test_help_catalog.py` (same pages and anchors, every link resolves) |
| a glossary term | `help/en/glossary.md`, `help/de/glossary.md`, then the first mention on every page and in every `more` text | `tests/test_help_glossary.py`; `tests/test_help_search.py` (search finds it) |
| a picture | `PICTURES` in `scripts/make_screenshots.py`, the pages of both languages; run the script | `tests/test_help_catalog.py` (file exists, same pictures in both languages); `tests/test_make_screenshots.py` |
| a link that runs a command | a menu entry first (`MainWindow._build_help_menu`, its four texts in `texts/en.toml` and `texts/de.toml`); then `help_actions` in `MainWindow.__init__`, a name constant in `constants.py`, the pages of both languages; a test in `tests/test_window_demo.py` that clicks the link | `tests/test_window_demo.py` (every link name is in `help_actions`); `tests/test_help_catalog.py` (same links in both languages) |

## Pages and sections

- A page is `<page>.md`; pages in subfolders (`measures/daily.md`) are
  named with the folder (`measures/daily`).
- The first line is the title (`# Title`); the title is what page lists
  and search results show.
- A section that other places link to gets an anchor after its heading:
  `## Running the import {#run}`. Anchors are English, lower case, with
  hyphens, and identical in both languages, because links use them.
- Link to another page by its file (`[import wizard](import.md)`,
  `[escapes](measures/fence_timeline.md#escapes)`) or with the help scheme
  (`help://glossary#thi`). Relative paths are taken from the language
  folder, whatever page they are on.
- `<!-- pages: vendors -->` on a line of its own becomes a list of the
  pages in that folder, sorted by title.
- German uses *Du*, and the menu names as the German interface writes
  them (*Datei → Daten importieren…*).

The tooltips and *What's this?* texts are not help pages: they live in
`src/fencelens/resources/texts/<language>.toml` (`tip`, `more`, `help`).
`more` may contain help links in Markdown form
(`[pulse](help://glossary#pulse)`); everything else in it is shown as
plain text.

## Glossary terms

A term is a section of `glossary.md`. Its heading is the term; other
forms that count as the same term (a plural is found by itself, a
synonym is not) go into a comment on the next line:

```markdown
## Sound cue {#sound-cue}
<!-- also: audio cue -->

The tone a collar plays when the animal nears the fence ...
```

Then, on **every** help page and in **every** `more` text of both
languages, the first mention of the term must be the link to its section:

```markdown
The collars give [sound cues](help://glossary#sound-cue) at the fence.
```

Rules the test applies:

- A mention starts at a word start; only the case of the first letter is
  ignored (`Pulse` and `pulse`, but not `PULSE`).
- Mentions inside code (`` `pulse` ``), in headings and in the text of a
  link to somewhere else do not count.
- The glossary page itself does not need to link its own terms.

`tests/test_help_glossary.py` names the page and the term that is not
linked. Both languages must have the same anchors. Each glossary page is
sorted by its own headings, so a term can sit at a different place in
each language.

## Pictures

Pictures are PNG files in `help/<language>/images/`, referenced from a
page as `![What it shows](images/<name>.png)`, the path relative to the
language folder. The panel shrinks a picture to its width. Write the
alt text in the page's language; it is not searched.

Pictures are screenshots of the demo project (made-up data, so they can
be published). Never take them from a real project. To add one, add an
entry to `PICTURES` in `scripts/make_screenshots.py`: the picture's path
and a function that gets the open window and returns the widget to
photograph. Return the inner widget, not a scroll area around it, or the
picture shows only what is scrolled into view. All pictures are taken at
the same moment of the demo (`MOMENT_UTC`), in a window of `WINDOW_SIZE`.
Then run, from the checkout's folder:

```bash
conda activate fencelens
QT_QPA_PLATFORM=offscreen PYTHONPATH=src python scripts/make_screenshots.py
```

`PYTHONPATH=src` makes Python use this checkout; the script refuses to
run when fencelens is imported from another one, so it never writes into
a different copy. Run it again after any change to the window, the texts
or the demo, and commit the new PNGs with that change.

## Links that run a command

A link `[Open the demo project](fencelens:open-demo)` does not open a page:
the help panel sends `open-demo` to the main window, which looks it up in
`help_actions`. An unknown name shows a message in the status bar. To add
one:

1. Make the command a menu entry first (`MainWindow._build_help_menu` and
   its `label`, `tip`, `more`, `help` in both text files): the help link
   is a shortcut, and the command must work without the help.
2. Add the name as a constant in `src/fencelens/constants.py` (next to
   `OPEN_DEMO_ACTION`) and map it to the window's method in
   `help_actions` (`MainWindow.__init__`, `src/fencelens/gui/window.py`).
3. Use it in the pages of both languages.
4. Add a test to `tests/test_window_demo.py` that clicks the link
   (`window.help_panel._on_anchor_clicked(QUrl("fencelens:<name>"))`) and
   checks what it did. The name check alone does not test the method.
