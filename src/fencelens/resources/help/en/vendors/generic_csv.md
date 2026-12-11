# CSV files of other systems

Positions and fence events from a system fencelens does not know can be
read through a *column mapping*: a small JSON file that says which column
holds what. Save it once and use it for every export of that system.

```json
{
  "name": "Farm logger",
  "fixes": {
    "columns": {"animal": "Tier", "time": "Zeit", "lat": "Breite", "lon": "Laenge"},
    "time_zone": "Europe/Berlin",
    "time_format": "%d.%m.%Y %H:%M:%S"
  },
  "cue_events": {
    "columns": {"animal": "Tier", "time": "Zeit", "kind": "Signal"},
    "words": {"Ton": "sound", "Strom": "pulse"}
  }
}
```

Command line: `fencelens-import --mapping logger.json --project study.fencelens --site Farm *.csv`

## Columns {#columns}

| Section | Needed | Optional |
|---|---|---|
| `fixes` | `animal`, `time`, `lat`, `lon` | `collar_id` |
| `cue_events` | `animal`, `time`, `kind` | `n_cues`, `fence_name`, `lat`, `lon` |

The `cue_events` section is optional. Its `words` translate the system's
words into `sound`, `pulse` and `escape`. Without an `n_cues` column each
row is one cue; rows with a count of 0 are not events.

Positions and cue events may be in two files or in one. In a single file,
rows with an empty cue column are positions only. If the preset has a
`cue_events` section, the files must contain its columns.

## Times {#times}

- Times with an offset (`2026-06-01T10:00:00+02:00` or `…Z`) need nothing
  more.
- Times without an offset need `time_zone`, the zone the times were
  written in. During the autumn clock change one local hour happens
  twice. fencelens places these times by each animal's rows in file
  order: before the step back in time they are summer time, after it
  winter time. If an animal's rows do not show the step (for example a
  single cue in that hour), the import stops with the row named. Times in
  the hour skipped in spring do not exist and also stop the import.
- `time_format` is needed only when times are not written as
  `2026-06-01 10:00:00`; it uses Python's `strptime` codes (`%d` day,
  `%m` month, `%Y` year, `%H` hour, `%M` minute, `%S` second). For times
  with an offset in another layout, include `%z` and leave out
  `time_zone`.
