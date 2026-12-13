# Monil exports

A Monil export has three CSV files per site. fencelens needs all three and
recognises them by their column names, not by their file names.

| File | Columns | Content |
|---|---|---|
| GNSS | `time`, `device_id`, `short_id`, `last_latitude_deg`, `last_longitude_deg` | Positions, every 1 to 20 min |
| Events | `Short ID`, `Time`, `Event Type`, `Fence Name`, `Latitude (deg)`, `Longitude (deg)` | [Sound cues](help://glossary#sound-cue), [pulses](help://glossary#pulse) and escapes |
| Fences | `fence_id`, `name`, `type`, `point_seq`, `longitude`, `latitude`, `timestamp` | Virtual fences, one row per corner |

## What fencelens does with them {#handling}

- The animal is the collar's `short_id`, kept as text so leading zeros
  stay (`002889`).
- Monil's `epulse` becomes *pulse*; `sound` and `escape` keep their names.
- Spaces at the end of fence names are removed, so `Weide 3 ` and
  `Weide 3` are the same fence.
- Each `fence_id` is one version of a fence. It has a border and up to two
  [exclusion zones](help://glossary#exclusion-zone) (`exclusion_zone_1`, `exclusion_zone_2`).
- All times are stored in UTC.

## Open questions {#open-questions}

- What `timestamp` in the fence file means (created, sent to the collars,
  or activated) is not yet confirmed by Monil.
- Whether `last_latitude_deg` is a new fix or the last known position
  repeated is not yet confirmed.

Until then, the import report lists fence names that were used for several
versions, because an event names the fence, not the version.
