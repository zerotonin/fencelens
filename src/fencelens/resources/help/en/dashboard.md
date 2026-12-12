# Dashboard

The dashboard plays one site back in time: the herd on the map, the fence
active at that moment, the panels on the right and the whole recording as
a timeline below.

## Opening a project {#opening}

*File → Open project…* opens a project file (`.fencelens`). Its sites are
listed in the site picker above the dashboard. Loading a site takes a few
seconds. If its measures have not been derived yet, fencelens asks first:
deriving works out the fence timeline and daily measures and stores them in
the project file (the same as `fencelens-derive`).

## Playing back {#playback}

| Control | Key | What it does |
|---|---|---|
| Play | Space | Play or pause |
| Step back / forward | Left / Right | One time step |
| Previous / next cue | Ctrl+Left / Ctrl+Right | Jump to the previous or next cue of any animal |
| Whole site | Home | Show every place an animal was seen |

A *time step* is the site's usual interval between positions (often 1 or
2 minutes). Each animal is shown at its last position: from this step, or
held from an earlier step for up to 30 minutes, drawn faded and with its
age in the panel and table. After 30 minutes without a position the animal
disappears from the map until it sends one again. The
speed is given in site minutes per second. The clock shows the site's
local time with its abbreviation (for example CEST); type a time to jump
there. The slider spans the whole recording.

## Map {#map}

Each dot is one animal, coloured by where it is against the fence active
at that moment:

| Colour | Place |
|---|---|
| bluish green | inside the fence |
| vermilion | outside the fence |
| reddish purple | in an exclusion zone |
| grey | no known fence (switching or unknown period) |
| faded | a position held from an earlier step (up to 30 minutes old) |

The blue line is the border of the active fence version; dashed reddish
purple areas are its exclusion zones. When the fence changes during playback, the
map switches to the new version. The black cross is the herd centre, the
orange ring the selected animal. The faint grey squares show everywhere any
animal was seen. Click a dot to select the animal; scroll to zoom, drag to
move.

## Panels {#panels}

- **Time and herd**: local time and UTC, study day, how many animals sent a
  position in this step and how many are shown (held positions included),
  the mean distance of those shown to the herd centre, GNSS precision.
- **Fence**: the fence period now: clear, switching or unknown, with its
  start and end ([how periods are found](measures/fence_timeline.md)).
- **Selected animal**: place, depth (distance to the fence line; positive in
  a forbidden area), distance to the herd centre, cues today (since local
  midnight) and so far, and the success ratio.
- **Herd**: one row per animal; click a header to sort, a row to select.
- **Weather** and **Space weather**: the values of the current hour. These
  panels are hidden when the site has no weather or the project no space
  weather.

## Timeline {#timeline}

The rows show, per hour: herd cues, the share of expected positions
(animals × time steps), air temperature and THI, and the highest Hp30.
Rows without data are left out. The time axis is the site's local time,
summer time included (its zone is named under the axis). Shading marks times when the fence is not
known for sure (yellow), GNSS precision is reduced by a geomagnetic storm
(purple) and no animal sent a position for over an hour (grey). Click or
drag the black line to move in time.

## Map background {#background}

*View → Map background from OpenStreetMap* draws map tiles under the
positions. Downloading tiles tells the OpenStreetMap server where a site
lies, so fencelens asks for each site before its first download. Each
request sends your computer's IP address (as every web request does), the
tile numbers, and the program name and version; nothing else. At most 64
tiles are fetched per site; large sites get a coarser map. Tiles are kept
on this computer and reused without asking. Switching the background off
removes it from the map and stops any download. The map then credits
"© OpenStreetMap contributors", as the tile licence requires.

## Export {#export}

*File → Export view…* writes six files next to the chosen name:
`<name>_map.png`, `.svg` and `.csv` (the herd at the current time, with
positions in degrees and times in UTC) and `<name>_timeline.png`, `.svg`
and `.csv` (the hourly series). SVG text stays editable in Inkscape. If a
file cannot be written (a read-only folder, a full disk), fencelens says so
and nothing is reported as written.
