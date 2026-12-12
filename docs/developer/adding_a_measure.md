# Adding a daily measure

A daily measure is one column of the daily table: one value per animal and
local day. This page walks through adding one, using a made-up example,
*share of positions within 5 m of the fence line* (`share_near_line`).

## 0. Before you start

- Decide what the value is on a day **without positions**. Anything that
  depends on positions must be missing (NaN) then, not 0: a dead collar
  must not look like a calm animal.
- Decide whether it needs a placed position (inside/outside), so whether
  positions in switching or unknown fence periods count. They have
  `place == Place.NO_FENCE` and no `depth_m`.
- Thresholds go into {py:mod}`fencelens.constants` with a comment saying
  where the number comes from.

## 1. The column

Add the name and SQL type to `DAILY_COLUMNS` in
{py:mod}`fencelens.model.derived`. The order there is the order of the
table, the CSV export and the API. Leave out `NOT NULL` unless the value
exists on every animal-day.

## 2. The computation

In {py:mod}`fencelens.measures.daily`:

- Per-position measures go into `summarise_positions`, which groups the
  placed positions by `animal_id` and local `day` (`day` is the local date
  as a naive midnight; positions arrive sorted by animal and time).
- Event-based measures go next to `count_events`; episode-based next to the
  episode count in `build_daily_table`.
- `NEEDS_POSITIONS` is only for **counts** whose absence means 0: they are
  filled with 0, then blanked on days without positions. A share, a mean
  or a time of day must not go there (0 would read as a value, 0 h as
  midnight); blank it yourself with `.where(has_positions)` or let the
  grouping leave it missing.
- Times of day: convert to the site's time zone inside your function
  (`time.dt.tz_convert(zone)`); never compare UTC hours with local ones.

Weather measures belong in {py:mod}`fencelens.measures.weather`
(`summarise_hours`); they reach the table through the day join.

## 3. Project format: nothing to do

`DAILY_COLUMNS` is also the SQL table, but derived tables are results.
When a project is opened whose derived tables have other columns than the
code, they are emptied and recreated
({py:func}`~fencelens.model.derived_store.rebuild_stale_derived`), and
`fencelens-report` asks the user to derive again. So a new or changed
measure needs **no** `SCHEMA_VERSION` bump and no upgrade step. Bump the
format only for the stored data itself (sites, fixes, weather).

## 4. Tests

Check first whether an animal-day of the synthetic site in
`tests/fence_data.py` shows your case (for example, no position there lies
within a few metres of a line). If not, add positions to it and rerun the
whole suite, since every derive test uses it. Add a test to
`tests/test_measures_daily.py` with the expected value worked out by hand,
one for the day without positions (animal 2 on 2 June) and one for a day
without placed positions. A test that the stale tables are rebuilt exists
already (`tests/test_derive.py`).

## 5. Help and docs

Add a row to the column table of `resources/help/{en,de}/measures/daily.md`
(German uses *Du*).

## Check

```bash
bash scripts/redteam.sh
```
