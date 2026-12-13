# Import wizard

*File → Import data…* imports the export files of one site into a project
file and derives its measures. The command-line tool `fencelens-import`
does the same for batch work.

## Project file {#project}

Choose an existing project file or type the name of a new one;
`.fencelens` is added to the name if it is missing. A new file is only
created when the import succeeds. The page says what is missing (a name,
an existing folder) while *Next* is greyed out.

## Site {#site}

Give the site a short name, unique in the project, and its local time
zone (for example `Europe/Berlin`). Days and local times everywhere follow
this zone, including the clock changes; stored times are always UTC.

## Files {#files}

Add all export files of the site. fencelens recognises the supported
vendors by their columns and says which one it found. If no vendor fits,
the wizard says why; for CSV files of another layout, choose a column
mapping ([how to write one](vendors/generic_csv.md)).

## Running the import {#run}

*Import* on the files page starts the run; there is no way back from
here, so a site is never imported twice, and while the run lasts *Cancel*,
Esc and closing the window do nothing. The import reads and checks the files, writes the site into the
project file and derives the fence timeline and daily measures. Both
reports are shown: they list what was removed (duplicates, impossible
values) and what needs a look.

- If reading or storing fails, nothing is added to the project (a new
  project file is removed again). Close the wizard and start it again with
  other files or another site name.
- If only deriving fails, the site stays stored and the report says why.
  When you choose the site in the dashboard, fencelens offers to derive it
  again.

*Finish* opens the new site in the dashboard.
