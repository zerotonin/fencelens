# Daily measures

One row per animal and local calendar day, from its first to its last
position. Days follow the site's time zone, so the days of the clock
changes last 23 and 25 hours. Times in the CSV export are UTC.

## Missing is not zero {#missing}

On a day without any position the collar was off or broken, so cues,
escapes and distances are left empty instead of counted as 0. The column
`n_fixes` shows how many positions there were. Likewise, on a day where no
position could be placed (no known fence, or a fence without polygon),
`share_outside` and `escape_episodes` are empty.

## Columns {#columns}

| Column | Meaning |
|---|---|
| `n_fixes` | Positions that day |
| `fix_coverage` | Share of the day's 10-minute slots (from local midnight) with at least one position |
| `distance_km` | Distance walked, summed over steps; steps across a gap of more than 60 min and steps faster than 5 m/s (GNSS jumps) are left out |
| `sound_cues`, `pulses`, `escape_events` | Cues counted by the collar |
| `success_ratio` | ([sound cues](help://glossary#sound-cue) − [pulses](help://glossary#pulse)) / sound cues: share of sound cues the animal turned at; empty without sound cues |
| `share_outside` | Share of placed positions in a forbidden area |
| `escape_episodes` | [Escape episodes](help://glossary#escape-episode) starting that day ([how they are found](measures/fence_timeline.md#escapes)) |
| `share_fence_unknown` | Share of positions in a switching or unknown [fence period](help://glossary#fence-period) |
| `fence_names` | Fences active that day |
| `air_temp_mean`, `air_temp_max` | Air temperature (°C), for days with values in all but 4 hours |
| `thi_mean`, `thi_max` | [Temperature-humidity index](help://glossary#thi) (NRC 1971) |
| `thi_adjusted_max` | THI adjusted for wind and solar radiation (Mader 2006) |
| `precipitation` | Rain (mm), only for days with every hour measured |
| `hp30_max` | Highest [Hp30](help://glossary#hp30) of the day |
| `is_gnss_storm` | 1 if Hp30 reached 6: positions that day may be less precise |

## Weather per variable {#weather}

Weather is combined hour by hour and variable by variable: the primary
source first, then the other sources by distance. So a nearby station
without radiation plus a farther one with it gives the adjusted THI. If
no source has a variable, the report says so and the column stays empty.
Temperature and humidity are averaged per hour; rain and sunshine are
summed only for complete hours. An hour counts to the day it starts in.
Daily temperature and THI need values in all but 4 hours of the day, so a
day with the afternoon missing gets no maximum rather than a morning one.

Adding or changing weather does not update the stored daily table: run
`fencelens-derive` again afterwards.

Space weather values label the start of their half hour, weather values
the end of their step; fencelens accounts for both.
