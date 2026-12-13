# Glossary

The terms fencelens uses, in alphabetical order. Help pages and the
explanations behind Shift+F1 link here the first time they mention one.

## Escape episode {#escape-episode}

A run of at least two positions in a forbidden area (outside the active
fence or in an exclusion zone) that reaches at least 10 m deep, more than
the usual GNSS error. It ends at a position inside, at a change of fence
version or at a gap of more than 60 min, and counts only if the animal was
inside just before. fencelens finds episodes from the positions alone, so
they work the same for every vendor; the *escape* events in the vendor
files are the collar's own judgement ([details](measures/fence_timeline.md#escapes)).

## Exclusion zone {#exclusion-zone}

An area inside a virtual fence that the animals must not enter, such as a
pond, a tree group or a field trial. Positions in it count as forbidden,
like positions outside the fence.

## Fence period {#fence-period}

A stretch of time with one answer to "which fence was active": *clear*
(one fence named by the collar events), *switching* (the herd moved to a
new fence and collars still report the old one) or *unknown* (no event
shows it). Positions in a switching or unknown period are neither inside
nor outside ([how periods are found](measures/fence_timeline.md#timeline)).

## Hp30 {#hp30}

A planetary index of geomagnetic activity for every half hour, from the
GFZ Helmholtz Centre for Geosciences; open-ended, like Kp on a finer time
grid. From Hp30 6 on, a geomagnetic storm can make GNSS positions less
precise, so fencelens marks those hours.

## Kp {#kp}

The planetary geomagnetic index for every three hours, from 0 (quiet) to
9 (extreme storm), from the GFZ. fencelens shows it next to Hp30 for
comparison with older studies.

## Pulse {#pulse}
<!-- also: electric pulse -->

The mild electric stimulus a collar gives when the animal keeps walking
on after the sound cue. Counted from the collar's event records.

## Sound cue {#sound-cue}
<!-- also: audio cue -->

The tone a collar plays when the animal reaches the virtual fence line.
If the animal turns, no pulse follows. Counted from the collar's event
records.

## Success ratio {#success-ratio}

(sound cues − pulses) / sound cues: the share of sound cues at which the
animal turned back without a pulse. Empty for an animal-day without a
sound cue.

## THI {#thi}
<!-- also: temperature-humidity index -->

The temperature-humidity index, a measure of heat load on cattle from
air temperature and relative humidity (NRC 1971). The *adjusted* THI also
accounts for wind and solar radiation (Mader 2006) and needs both.

## Time step {#time-step}
<!-- also: fix interval -->

The usual interval between two positions of a collar at a site, for
example 1 or 2 minutes. Playback moves the herd one time step at a time.
