# Adding a dashboard panel

A panel is one box on the right of the dashboard: label/value rows for the
current time step. This page walks through adding one, using a made-up
example, *heat load* (`heat`): the hour's THI and how many hours of the
local day so far had THI ≥ 68.

Five places change; the fifth is the tests:

| # | File | What |
|---|---|---|
| 1 | `src/fencelens/playback/rows.py` | a `describe_<panel>(panels, k)` function returning rows |
| 2 | `src/fencelens/gui/dashboard/dashboard.py` | the import, one entry in `PANELS` and, if the panel can have nothing to show for a whole site, one `setVisible` line |
| 3 | `src/fencelens/resources/texts/en.toml`, `de.toml` | the panel's four control texts and its row labels |
| 4 | `src/fencelens/resources/help/en/dashboard.md`, `de/...` | one bullet under *Panels* |
| 5 | `tests/test_playback_rows.py` (and `tests/test_dashboard.py` if hidden) | the rows on the synthetic site |

Nothing else needs to know about the panel: the dashboard builds a box per
`PANELS` entry, translates it and refreshes it at every step; the text
tests check both languages and the four control texts. The boxes appear
in `PANELS` order, followed by *Selected animal* and *Herd*.

## 0. Before you start

- Compute in `playback`, never in a widget: everything shown must be
  testable without Qt (`fencelens.playback` may not import Qt; the import
  contracts fail otherwise).
- Numbers come from the {py:class}`~fencelens.playback.view.SiteView`
  arrays or its stored derived tables. If you need a new per-step array,
  add it in `build_site_view` and say why in its docstring.
- Thresholds go into {py:mod}`fencelens.constants` with their source.
- A value that is not there is a dash, never 0. `values.number(...)`
  writes `–` for NaN, `values.local(...)` and `values.utc(...)` write `–`
  for NaT; a count is `str(int(n))`, and 0 is a real count.
- Say the clock: times are written with `values.local(...)` (zone
  abbreviation) or `values.utc(...)`.

### What a panel can read

| Source | What | Columns or shape |
|---|---|---|
| `view.steps`, `view.step` | the time steps (UTC) and their length | `DatetimeIndex` |
| `view.x_m`, `y_m`, `place`, `depth_m` | last position per step and animal | steps × animals |
| `view.cues[kind]`, `view.cue_totals[kind]` | cues per step, running totals | steps × animals |
| `view.day_start_of_step` | first step of the local day of each step | steps |
| `view.weather`, `view.space_weather` | hourly weather (with THI), held Hp30/ap30/Kp | indexed by hour / step |
| `view.stored.episodes` | escape episodes | `label, animal_id, start_time, end_time, n_fixes, max_depth_m, fence_id` |
| `view.stored.daily` | daily measures per animal | `label, animal_id, day` and the columns of `DAILY_COLUMNS` in {py:mod}`fencelens.model.derived` |
| `view.stored.periods` | fence periods | the columns of `PERIOD_COLUMNS` |

Ready-made helpers live in {py:mod}`fencelens.playback.series`:
`compute_positions`, `compute_herd_snapshot`, `compute_cues_today` and
`compute_cues_so_far`, and `locate_steps(view, times)` for rows of the
stored tables. `locate_steps` gives the step of each time (−1 before the
recording; it does not clip like `view.step_of`). "Up to now" is
`steps <= k`; "today" adds `steps >= view.day_start_of_step[k]`.

## 1. The rows

In {py:mod}`fencelens.playback.rows`, add a function with the signature
of the others; `k` is the time step:

```python
def describe_heat(panels: Panels, k: int) -> Rows:
    view, values = panels.view, panels.values
    if not view.has_weather:
        return [values.row("weather_status", values.texts.text("dashboard.no_weather"))]
    ...
    return [values.row("heat_thi", values.number(thi, 1)), ...]
```

`values.row(key, value)` looks up the label `dashboard.row.<key>`. All
panels share the one `[dashboard.row]` table, so start every new key with
the panel's key (`heat_thi`, `heat_hours_today`) unless you mean the same
row as an existing panel. Keep the function under 40 lines; helpers go
below it.

## 2. The box

In {py:mod}`fencelens.gui.dashboard.dashboard`, import the function in the
`from fencelens.playback.rows import (...)` block and add it to `PANELS`;
the key names the box and its texts (`dashboard.panel.<key>`):

```python
PANELS = {..., "heat": describe_heat}
```

Hide the box only when it can never show anything for the whole site
(no weather, no fences), not when a count is 0. The line goes in
`Dashboard.__init__` next to the weather one:
`self.boxes["heat"].setVisible(view.has_weather)`.

## 3. The texts

In both `texts/en.toml` and `texts/de.toml` (German addresses the reader
with *Du*):

```toml
[dashboard.panel.heat]
label = "Heat load"
tip = "THI now and hours of heat stress today."
more = "The hour's temperature-humidity index and how many hours of the local day so far reached THI 68."
help = "help://dashboard#panels"
```

and one label per row key under `[dashboard.row]`. `help` may point at
any help page and section that explains the numbers best (for example
`help://measures/fence_timeline#escapes`); the help tests fail if the
section does not exist. A text that is the same in both languages (a
symbol such as `THI`) goes into `SAME_IN_EVERY_LANGUAGE` in
`tests/test_i18n.py`.

## 4. The help

Add one bullet to the *Panels* section of `help/en/dashboard.md` and
`help/de/dashboard.md` saying what each row means and where the number
comes from.

## 5. Tests

In `tests/test_playback_rows.py`, check the rows on the synthetic site
(the `view` fixture: `playback_data.build_view(with_weather=True)`): the
values at a step you can work out by hand, and the dash or status row
where data is missing. For a site without some data, change one part of
the view: views are frozen dataclasses, so use `dataclasses.replace`, for
example
`replace(view, stored=replace(view.stored, episodes=view.stored.episodes.iloc[0:0]))`.
If you hide the box, add the hidden case to `tests/test_dashboard.py`
(`test_panels_without_data_are_hidden` shows how). That file already
checks that every box has its tip and help link and follows the language
switch.

Run the gate before committing:

```bash
bash scripts/redteam.sh
```
