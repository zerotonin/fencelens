# Fence timeline and escape episodes

Command line: `fencelens-derive --project study.fencelens` derives the
timeline, the [escape episodes](help://glossary#escape-episode) and the [daily measures](measures/daily.md) for every
site and stores them in the project file. `--csv results` also writes them
as CSV files; `fencelens-report` shows the report again later.

## Which fence was active when {#timeline}

Vendor files say when each fence version was saved and which fence each
cue event came from, but not when a fence was sent to the collars. The
timeline therefore follows the events:

- A **run** is a stretch of events naming one fence. A fence can come back
  later as a new run.
- Collars pick up a new fence at their next sync, so for up to 2 h some
  still report the old fence. Those late events make the two runs
  **overlap**; the overlap is the switch.
- Without an overlap the new fence took over between the last event of
  the old one and the first of the new one. A version of the new fence
  saved in that gap narrows the switch: the old fence holds until the new
  one was first saved.
- Before the first event the fence is **unknown**. After the last event
  the last fence is held for 3 days, then unknown: nothing later shows it
  was still in use.
- Inside a stretch with a known fence, the active **version** is the
  latest one saved before. A version saved while the fence is in use
  starts a new period.

Each period is *clear* (one fence), *switching* (with the fences in
question) or *unknown*.

## What the report asks you to check {#findings}

| Finding | Meaning |
|---|---|
| Stretches without a known fence, longer than 12 h | A switch or start nobody can date from the data. Positions in it count for no fence. Ask the farm which fence was active. |
| No fence event for more than 3 days | The fence is only assumed unchanged; a quiet herd and a fence removed look the same. |
| Events before the first saved version | The saved time is the last edit, not the first send; the earliest version is used for the time before. |
| Fences never named by an event | Planned or test fences, or a fence without any cue. |
| Fences without a saved polygon | Events name the fence but the export has no polygon for it: positions under it are neither inside nor outside, and escape episodes cannot be found. |
| Fence versions without a usable border | The version is left out; positions under it get no place. |
| Periods in which fewer than 50 % of the positions lie inside | A wrong polygon (another paddock, corners swapped) or a fence no longer in use while the timeline still holds it. Check before using the shares outside of that period. |

## Inside, outside, exclusion zone {#positions}

Every position is placed against the fence version active at its time:
inside a border and outside every [exclusion zone](help://glossary#exclusion-zone) is *inside*; anything
else is *outside* or *in an exclusion zone*. A version may have several
border rings (separate paddocks). Its distance to the nearest
fence line is stored as depth: positive in a forbidden area, negative
inside. Positions in a switching or unknown period get no place.

## Escape episodes {#escapes}

An escape episode is a run of at least two positions in a forbidden area
that reaches at least 10 m deep, more than the usual GNSS error; a single
position outside is a GNSS jump. It ends at a position inside, at a
change of fence version or at a gap of more than 60 min. It only counts
if the position just before it, under the same fence version, was
inside: an animal already outside when a fence starts (a herd being
moved) has not been seen escaping.

Collars report escapes of their own (the *escape* cue events). The two
measures differ: the collar decides with its own rules, the episodes come
from the positions alone and work the same for every vendor.
