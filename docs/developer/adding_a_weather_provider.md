# Adding a weather provider

A new online weather service touches these places:

| # | Where | What |
|---|---|---|
| 1 | `src/fencelens/weather/<provider>.py` | the provider |
| 2 | `ONLINE_PROVIDERS` in `src/fencelens/weather/__init__.py` | one entry; the command-line sub-command is built from it |
| 3 | `pyproject.toml`, contract *Weather providers are independent of each other* | one line |
| 4 | `tests/test_weather_<provider>.py`, and one entry in `FAKES` of `tests/test_weather_conformance.py` | tests against a fake service |
| 5 | `src/fencelens/resources/help/{en,de}/weather/<provider>.md` | help pages |
| 6 | `docs/api.md`, the source table in `docs/usage.md`, the source list in `README.md` | one line each |

A logger or any other file format needs no provider: a weather preset
reads it (help page *Weather files and loggers*). If you find you need to
change anything else, report it as a design problem.

The template to copy is `weather/open_meteo.py` with
`tests/test_weather_open_meteo.py`: one request, a JSON answer, a position.
`weather/dwd.py` shows a provider with station lists and several files.

## 1. The provider module

An online provider has a `name` and two methods (see
{py:class}`~fencelens.weather.base.OnlineProvider`):

- `plan(request)` decides what to download and returns a
  {py:class}`~fencelens.net.FetchPlan`. Its `sent` lines say in plain words
  what each request reveals about the site. It may download public lists
  (as DWD does) but must not send anything about the site.
- `fetch(request, plan)` downloads the planned URLs and returns a
  {py:class}`~fencelens.model.series.SeriesBundle`.

If `plan` already knows the source label (DWD knows the station), put it
in `FetchPlan.label`: a source the site already has is then refused before
anything is downloaded.

`name` is stored with every source; use lower case with underscores
(`open_meteo`). The command-line name is the key in `ONLINE_PROVIDERS`
(`open-meteo`).

### What may be sent

- If the service needs a position, send
  {py:func}`~fencelens.weather.base.round_coordinates` of
  `request.require_centre()` (0.1°, about 10 km) and nothing finer. Say so
  in `sent`.
- Ask for {py:meth}`~fencelens.weather.base.WeatherRequest.padded_days`
  (whole UTC days) and cut the answer back with
  {py:meth}`~fencelens.weather.base.WeatherRequest.clip`.

### Network and errors

- Use only {py:func}`~fencelens.net.fetch_bytes` or
  {py:func}`~fencelens.net.fetch_text`; never `urllib` or `requests`.
  Import them into your module (`from fencelens.net import fetch_text`) so
  tests can replace them there.
- `net` already turns HTTP errors, timeouts and unreachable hosts into
  {py:class}`~fencelens.errors.FetchError` naming the host.
- Everything else that can go wrong with an answer must also end in a
  `FetchError` that names the service and the problem: not JSON, an error
  message sent with HTTP 200, missing keys, lists of different lengths,
  unreadable times. The command line shows a `FetchError` as one line; any
  other exception is a traceback and counts as a bug.

### The table

{py:func}`~fencelens.model.series.validate_series` checks the hand-over;
a failure there is a bug in the provider.

- **Columns:** exactly `WEATHER_COLUMNS` (`time`, then the variables of
  `WEATHER_UNITS` in `constants.py`). Variables the service does not offer
  are columns of `NaN`.
- **Units:** the shared units of `WEATHER_UNITS`. For other units use
  {py:func}`~fencelens.weather.units.convert` (K, °F, fraction, km/h, Pa,
  kPa, hours, seconds). Radiation delivered as energy per interval becomes
  a mean power: J/m² ÷ interval in seconds, or Wh/m² × 3600 ÷ interval in
  seconds.
- **Times:** UTC datetimes, sorted and unique. Weather times label the
  *end* of the interval for sums and means (as DWD and Open-Meteo do); a
  service that labels the start must be shifted by one step. See
  {py:mod}`fencelens.model.series`.
- **Repeated times:** identical repeats may be dropped. Repeats with
  different values are a `FetchError`, unless the service documents which
  one is right.
- **Missing values:** `NaN`. Do not clean or fill. The shared checks
  ({py:mod}`fencelens.model.series_checks`) clear impossible values and
  report gaps, empty variables, uncovered periods and far stations for
  every provider.

### The source

Fill {py:class}`~fencelens.model.series.SeriesSource` completely:

- `label`: unique per site and readable, naming the station or grid cell
  (`DWD 00433 Berlin-Tempelhof`, `Open-Meteo ERA5 52.50, 13.40`).
- `interval_minutes`: the time step.
- `licence` and the `attribution` text the licence asks for.
- `request`: `"\n".join(plan.sent)`.
- `position` and `distance_km`: the station or grid cell, and its distance
  from the site centre ({py:func}`~fencelens.geo.compute_distance_km`).

Provider-specific observations go into `SeriesBundle.findings` as
{py:class}`~fencelens.model.report.Finding`, with texts under
`[report.finding]` and `[report.example]` in
`src/fencelens/resources/texts/en.toml` and `de.toml`.

List the service's quirks in the module docstring, as `weather/dwd.py`
does.

## 2. Register it

Add one {py:class}`~fencelens.weather.ProviderEntry` to `ONLINE_PROVIDERS`:
a `title` for the command help, `sends` (what it sends, shown before
anything is planned), `build` (makes the provider from the option values)
and `options` (extra command-line options, name → help text). Set
`plans_offline=True` if `plan` needs no network; the dry run then shows
the exact `sent` lines. The sub-command, its options and the dry run
follow from the entry.

## 3. Tests

Fake the service; tests never go online. Replace `fetch_text` (or
`fetch_bytes`) in your module with `monkeypatch` and record the URLs.
Test at least:

- what is sent: the query holds the rounded position and the dates, and
  nothing finer;
- unit conversion and the time label;
- missing values;
- clipping to the padded period;
- one test per way the answer can be broken (see *Network and errors*).

Then add a function to `FAKES` in `tests/test_weather_conformance.py`
that installs your fake service (and a broken one when asked). The
conformance tests then check, for your provider as for every other: the
hand-over and the shared checks pass, the source is complete, no request
holds a position finer than 0.1°, and a broken answer is a `FetchError`.
The dry run is tested for every entry of `ONLINE_PROVIDERS` in
`tests/test_cli_weather.py`.

## 4. Help pages

Write `weather/<provider>.md` in `resources/help/en/` and
`resources/help/de/`. The first heading is the title in the help index,
which lists the folder by itself. Use the section anchors of the other
weather pages: `{#privacy}` (what is sent) and `{#variables}` (variables
and units). Both languages must have the same anchors; the tests check
this.

## Check

`bash scripts/redteam.sh` runs lint, the import contracts, the path and
data-file audit, the tests and the coverage gate. It also runs in a copy
without git; it then audits every file.
