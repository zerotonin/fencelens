# eShepherd data merged by ATB

ATB (Leibniz Institute for Agricultural Engineering and Bioeconomy) merges
the eShepherd collar data of a trial into one CSV file with one row per
animal and minute. fencelens reads the columns below and recognises the
file by them; all other columns are left out.

| Column | Content |
|---|---|
| `Unix_Timestamp` | Time in UTC |
| `LOM_X` | Ear-tag number; the animal |
| `Neckband_Number` | Collar number |
| `GNSS_Latitude`, `GNSS_Longitude` | Position |
| `Audio_Stimulus_Distinctive`, `Pulse_Stimulus_Distinctive` | [Sound cues](help://glossary#sound-cue) and [pulses](help://glossary#pulse) in this minute |
| `eShepherd parcel activation` | Name of the active parcel |

## What fencelens does with it {#handling}

- Every minute with cues becomes one fence event per kind, carrying the
  number of cues in that minute.
- The parcel name becomes the fence name of these events. The file holds
  no fence polygons, so the import has no fence versions.
- The local `Time` column is not read; `Unix_Timestamp` is already UTC.
- A minute can appear more than once, for example when the parcel changed
  in it. Its position and its cues are then counted once: the copy with a
  real position is kept, and copies with a different number of cues are
  reported as conflicts.
- A minute with more than 60 cues of one kind is reported, since it may be
  a jump in the collar's counter; it is kept.
- Weather, the animal register, the parcel log, fence distances, activity
  and ATB's own derived columns (such as `Outside`) are not imported.

## Open questions {#open-questions}

- The parcel outlines exist as separate shapefiles; reading them follows
  together with the fence timeline.
- Escapes are not marked in this file; they will be computed from the
  positions and parcel outlines.
