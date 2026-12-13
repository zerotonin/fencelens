# Dashboard

The dashboard plays one site back in time: the herd on the map, the fence
active at that moment, the panels on the right and the whole recording as
a timeline below.

![The dashboard on the demo project: one animal outside the fence](images/overview.png)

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
| Step back / forward | Left / Right | One [time step](help://glossary#time-step) |
| Previous / next cue | Ctrl+Left / Ctrl+Right | Jump to the previous or next cue of any animal |
| Whole site | Home | Show every place an animal was seen and the whole recording |

A *time step* is the site's usual interval between positions (often 1 or
2 minutes). Each animal is shown at its last position: from this step, or
held from an earlier step for up to 30 minutes, drawn faded and with its
age in the panel and table. After 30 minutes without a position the animal
disappears from the map until it sends one again. The
speed is given in site minutes per second. The clock shows the site's
local time, with the zone abbreviation (for example CEST) beside it; type a
time to jump there. The slider spans the whole recording.

## Map {#map}

Each dot is one animal, coloured by where it is against the fence active
at that moment:

| Colour | Place |
|---|---|
| bluish green | inside the fence |
| vermilion | outside the fence |
| reddish purple | in an [exclusion zone](help://glossary#exclusion-zone) |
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
- **Fence**: the [fence period](help://glossary#fence-period) now: clear, switching or unknown, with its
  start and end ([how periods are found](measures/fence_timeline.md)).
- **Selected animal**: place, depth (distance to the fence line; positive in
  a forbidden area), distance to the herd centre, cues today (since local
  midnight) and so far, and the [success ratio](help://glossary#success-ratio).
- **Herd**: one row per animal; click a header to sort, a row to select.
- **Weather** and **Space weather**: the values of the current hour. These
  panels are hidden when the site has no weather or the project no space
  weather.

## Timeline {#timeline}

The plots show, per hour:

- **Cues:** [sound cues](help://glossary#sound-cue), [pulses](help://glossary#pulse) and escape events of the whole herd.
- **Positions:** the positions received as a share of those expected,
  that is every animal of the site sending one position per time step. A
  dip means collars went quiet (flat battery, no GNSS fix, out of radio
  range); an animal that joined late or left early also lowers it.
- **Share outside:** of the positions with a known fence, the share outside
  the border or in an exclusion zone, counted as in the daily table. The
  axis fits the values, so read the numbers.
- **Distance walked:** metres per animal and hour, averaged over the
  animals that sent a position in that hour. Steps across a gap of more
  than an hour, or faster than an animal moves (GNSS jumps), count zero, as
  in the daily table; the hours of a day add up to its distance there.
- **Weather:** air temperature and [THI](help://glossary#thi). **[Hp30](help://glossary#hp30):** its highest value in the
  hour, with the storm threshold dotted.

Choose which plots to show under *View → Timeline plots*; your choice is
kept for every site. Plots without data are left out and greyed out in the
menu. The time axis is the site's local time, summer time included (its
zone is named under the axis). Shading marks times when the fence is not
known for sure (yellow), GNSS precision is reduced by a geomagnetic storm
(purple) and no animal sent a position for over an hour (grey).

Click anywhere in a plot, or drag the black line, to move the map and the
panels to that time. The mouse wheel zooms in time and dragging moves along it;
*Whole site* (Home) shows the whole recording again. Drag the bar between
the map and the timeline to give the plots more room; when more plots are
chosen than fit, use the timeline's scroll bar to see the rest.

## Map background {#background}

*View → Map background from OpenStreetMap* draws map tiles under the
positions. It is on from the start. Downloading tiles tells the
OpenStreetMap server where a site lies: each request sends your computer's
IP address (as every web request does), the tile numbers, and the program
name and version; nothing else. The status bar says so whenever tiles are
downloaded. At most 64 tiles are fetched per site; large sites get a
coarser map. Tiles are kept on this computer and reused. Switch the
background off if a site's location must not leave your computer: nothing
is downloaded while it is off, and the choice is kept. The map credits
"© OpenStreetMap contributors", as the tile licence requires.

## Export {#export}

*File → Export view…* writes six files next to the chosen name:
`<name>_map.png`, `.svg` and `.csv` (the herd at the current time, with
positions in degrees and times in UTC) and `<name>_timeline.png`, `.svg`
and `.csv` (the hourly series). SVG text stays editable in Inkscape. If a
file cannot be written (a read-only folder, a full disk), fencelens says so
and nothing is reported as written.
