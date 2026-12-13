# Import wizard

*File → Import data…* (Ctrl+I), or *Import data…* in a window without a
project, imports the collar export files of one site into a project file,
adds weather and space weather if you choose, and derives the site's
measures. It also adds weather to a site imported before. The
command-line tools `fencelens-import`, `fencelens-weather` and
`fencelens-spaceweather` do the same for batch work.

## Project file {#project}

Choose an existing project file or type the name of a new one;
`.fencelens` is added to the name if it is missing. A new file is only
created when the import succeeds. The page says what is missing (a name,
an existing folder) while *Next* is greyed out.

## Site {#site}

**A new site:** give it a short name, unique in the project, and its local
time zone (for example `Europe/Berlin`). Days and local times everywhere
follow this zone, including the clock changes; stored times are always
UTC.

**A site already in this project:** choose it from the list. The collar
files are not read again; the wizard goes straight on to weather and
space weather and derives the site's measures again at the end. Use this
to add a second weather source, or to try again after a fetch failed.

## Collar files {#files}

Add all export files of the site. fencelens recognises the supported
vendors by their columns and says which one it found. If no vendor fits,
the wizard says why; for CSV files of another layout, choose a column
mapping ([how to write one](vendors/generic_csv.md)).

## Weather {#weather}

Choose where the site's weather comes from:

- **No weather** adds nothing and sends nothing. This is the choice the
  page starts with.
- **German Weather Service (DWD), online** ([details](weather/dwd.md)):
  the nearest station that covers the study period, or the station whose
  id you type.
- **Open-Meteo (ERA5), online** ([details](weather/open_meteo.md)):
  hourly model values anywhere on Earth.
- **Weather files with a preset** ([details](weather/files.md)): logger
  or other files; the preset (JSON) says how to read them. Nothing is sent.

When you pick an online source, the page says what it sends, before
anything is sent. If the site already has weather, the page lists its
sources and offers to make the new one the *primary* source, the one the
dashboard and the daily measures use.

## Space weather {#space-weather}

Space weather ([Hp30](help://glossary#hp30), ap30 and
[Kp](help://glossary#kp)) holds for the whole project; the page says which
period the project already has. Choose **GFZ Potsdam, online** for the
period of this site, **GFZ files or a CSV** saved before
([details](weather/space_weather.md)), or nothing.

## Running the import {#run}

*Import* on the space-weather page starts the run; there is no way back from
here, so a site is never imported twice, and while the run lasts *Cancel*,
Esc and closing the window do nothing. The run reads and checks the
collar files and writes the site into the project file, adds the weather
and space weather you chose, and derives the fence timeline and daily
measures. The reports list what was removed (duplicates, impossible
values), what was sent to which service, and what needs a look.

- If reading or storing fails, nothing is added to the project (a new
  project file is removed again). Close the wizard and start it again with
  other files or another site name.
- If fetching or reading weather or space weather fails, the site stays
  stored, the report says why, and the measures are derived without it.
  Start the wizard again and choose *A site already in this project* to
  try once more.
- If only deriving fails, the site stays stored and the report says why.
  When you choose the site in the dashboard, fencelens offers to derive it
  again.

*Finish* opens the new site in the dashboard.
