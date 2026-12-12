# Adding a timeline plot

A timeline plot is one row of the timeline below the map: one or more
hourly series of the whole recording. The user switches it on and off
under *View → Timeline plots*; that menu is built from the same list, so
it needs no code of its own. This page walks through a made-up example,
*lying* (`lying`): the share of positions per hour at which the animal had
not moved since its previous position.

Up to eight places change; the last is the tests:

| # | File | What |
|---|---|---|
| 1 | `src/fencelens/constants.py` | a threshold the plot uses, with a comment saying where it comes from |
| 2 | `src/fencelens/measures/daily.py` | only if the rule you share with the daily table has to be split first (§0) |
| 3 | `src/fencelens/playback/hours.py` (`summarise_bins`, `HOUR_COLUMNS`) | the per-animal hourly count, if the plot needs every position |
| 4 | `src/fencelens/playback/series.py` (`summarise_herd_bins` or `build_timeline_series`) | the herd column the plot draws |
| 5 | `src/fencelens/gui/dashboard/style.py` | the series colour in `SERIES_COLOURS` |
| 6 | `src/fencelens/gui/dashboard/timeline.py` | one `Row` in `ROWS` |
| 7 | `src/fencelens/resources/texts/en.toml`, `de.toml`; `help/en/dashboard.md`, `help/de/...` | axis label, legend name, the menu entry's four texts; one bullet in *Timeline* |
| 8 | `tests/test_playback_hours.py`, `tests/test_playback_series.py`, `tests/test_window_project.py` | the counts by hand, a bin without data, the rows the synthetic site shows |

## 0. Before you start

- Compute in `playback`, never in the widget: the timeline only draws
  columns of `build_timeline_series`.
- A bin without data is NaN, never 0: a silent collar must not look like a
  quiet animal.
- Bins start on the site's **local** hours (`view.bin_origin`), so the
  hours of a local day are whole bins even in zones half an hour off UTC.
  Any resampling you add passes `origin=view.bin_origin`.
- If the number also exists per day in the daily table, use the **same
  rule** from {py:mod}`fencelens.measures.daily`, so the hours add up to
  the day (`test_hours_add_up_to_the_daily_table` checks this in three
  time zones). Use the function that states the rule: `find_outside` for
  inside/outside, `compute_steps` for distance. If that function returns
  only a result and you need the rule behind it (for example
  `compute_steps` gives 0 both for a real 0 m step and for a skipped gap or
  GNSS jump, so it cannot tell you whether a step counted), split the rule
  out into its own function in `measures/daily.py`, make the old function
  use it, and use it in `hours.py`. Never write the rule a second time.
- `SiteView` grids keep only the last position per step and animal. A
  plot that needs every position (distances, counts) reads `view.hours`,
  built once at load by `summarise_bins` in `playback/hours.py`. The herd
  value per bin is computed from it in `summarise_herd_bins`, which lives
  in `playback/series.py`.

### What a plot can read

| Source | What | Shape |
|---|---|---|
| `view.hours` | per animal and local hour: the columns of `HOUR_COLUMNS` (`n_fixes`, `distance_km`, `n_placed`, `n_outside` today) | rows (`bin`, `animal_id`) |
| `view.cues[kind]`, `view.place` | per step and animal | steps × animals |
| `view.weather`, `view.space_weather` | hourly weather (with THI), held Hp30/ap30/Kp | indexed by hour / step |

## 1. The column

Add the per-animal count to `HOUR_COLUMNS` and `summarise_bins` (for
example `n_lying`), then the herd column in `summarise_herd_bins` (for
example `share_lying = n_lying / n_fixes`, `.where(n_fixes > 0)`). Name
the column after what it holds. A new `HOUR_COLUMNS` entry must also go
into:

- the hand-made `hours` frame in
  `test_herd_bins_average_walkers_and_pool_placed_positions`
  (`tests/test_playback_series.py`), or that test raises `KeyError`;
- the table above and the `SiteView` docstring in `playback/view.py`,
  which list the columns.

`summarise_herd_bins` has no row for an hour without positions; the NaN
appears only after the join in `build_timeline_series`. Test it there (§6).

## 2. The colour

Add `"share_lying": WONG[...]` to `SERIES_COLOURS`. Use the colour the map
already gives the same thing (outside is vermilion everywhere). If nothing
on the map matches, take a Wong colour not yet used in `SERIES_COLOURS`.

## 3. The row

Add a `Row` to `ROWS`; its position in the tuple is its position on
screen and in the menu:

```python
ROWS = (
    ...,
    Row("lying", (("share_lying", style.SERIES_COLOURS["share_lying"]),), SHARE_TOP),
)
```

The third field fixes the y axis from 0 to `y_top`. Use `SHARE_TOP` for a
share whose whole range matters (positions received, mostly near 1).
Leave it out to fit the data, for a share that is usually small (share
outside, a few per cent) and would be a flat line on a 0 to 1 axis. A row
whose columns are all NaN for a site is left out and greyed out in the
menu.

## 4. The texts

In both `texts/en.toml` and `texts/de.toml` (German uses *Du*):

```toml
[dashboard.timeline]
lying = "lying"            # axis label

[dashboard.series]
share_lying = "share of positions lying"   # legend

[menu.view.timeline.lying]
label = "&Lying"
tip = "Show the share of positions per hour at which the animals lay."
more = "..."
help = "help://dashboard#timeline"
```

Pick a menu accelerator (`&`) not used by the other entries in that
language. A text that is the same in both languages (a unit such as `m/h`)
goes into `SAME_IN_EVERY_LANGUAGE` in `tests/test_i18n.py`. When a text
quotes a constant ("less than 5 m"), name the constant next to it in a
TOML comment, so that changing the constant finds the text by grep.

## 5. The help

Add one bullet to the list in the *Timeline* section of both help pages:
the plot's name in bold, what it shows and how it is counted.

## 6. Tests

- `tests/test_playback_hours.py`: the new count on a small hand-made
  `placed` frame you can work out by hand, including the cases the rule
  skips. If the number also exists per day, extend
  `test_hours_add_up_to_the_daily_table`.
- `tests/test_playback_series.py`: the herd column, and NaN for an hour
  without positions:
  `build_timeline_series(replace(view, hours=frame), "1h")` with a
  hand-made `hours` frame that leaves one hour out.
- `tests/test_window_project.py`:
  `test_hidden_timeline_plots_stay_hidden_for_the_next_site` and
  `test_hidden_timeline_plots_come_back_after_a_restart` list the rows the
  synthetic site shows, in `ROWS` order. Run them: if the synthetic site
  has data for the new plot, add its key.

Run the gate before committing:

```bash
conda activate fencelens
QT_QPA_PLATFORM=offscreen bash scripts/redteam.sh
```
