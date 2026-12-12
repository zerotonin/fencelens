# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — fences.timeline                                     ║
# ║  « which fence was active when »                                 ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Runs of events naming a fence, switch windows                   ║
# ║  narrowed by version times, versions split.                      ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Which fence was active when, from the events that name a fence.

Vendor files give each fence version the time it was saved and each event
the name of the fence it came from, but no log of when a fence was sent to
the collars. The timeline therefore follows the events:

- **Runs.** A run is a stretch of events naming one fence. A collar picks up
  a new fence at its next sync, so for a while some collars still report the
  old one; such late events of the previous fence join its run, and the two
  runs overlap. A fence can come back later as a new run.
- **Switches.** Where two runs overlap, the overlap is the switch. Otherwise
  the new fence took over between the last event of the old fence and the
  first of the new one. A version of the new fence saved in that gap narrows
  it: the old fence holds until the new one was first saved.
- **Edges.** Before the first run the fence is unknown, unless the first
  fence was saved after the data start (then the switch starts there).
  After the last event the last fence is held for ``FENCE_SILENT_DAYS``,
  then unknown: unlike a silence between two events of one fence, nothing
  later shows it was still in use.
- **Versions.** Within a clear stretch the active version is the fence's
  latest version saved before; a version saved while the fence was in use
  splits the stretch.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
import pandas as pd

from fencelens.constants import (
    FENCE_AMBIGUOUS_HOURS,
    FENCE_SILENT_DAYS,
    FENCE_SYNC_OVERLAP_HOURS,
    HOURS_PER_DAY,
    N_REPORT_EXAMPLES,
    SECONDS_PER_HOUR,
)
from fencelens.model.derived import PERIOD_COLUMNS
from fencelens.model.report import Finding
from fencelens.model.series import Period
from fencelens.model.times import to_utc_ns
from fencelens.model.vocabulary import FenceStatus


@dataclass
class Run:
    """Consecutive events naming one fence."""

    name: str
    first: pd.Timestamp
    last: pd.Timestamp

    def extend(self, time: pd.Timestamp) -> None:
        self.last = max(self.last, time)


@dataclass(frozen=True)
class Segment:
    """A stretch of the timeline before versions are resolved."""

    start: pd.Timestamp
    end: pd.Timestamp
    status: FenceStatus
    name: str | None = None
    candidates: tuple[str, ...] = ()


@dataclass(frozen=True)
class FenceTimeline:
    """Periods (``PERIOD_COLUMNS``, in time order) and what the report should say."""

    periods: pd.DataFrame
    findings: tuple[Finding, ...]


def build_fence_timeline(
    events: pd.DataFrame, fences: pd.DataFrame, period: Period
) -> FenceTimeline:
    """The fence timeline of one site over ``period`` (first to last position).

    Args:
        events: time, fence_name (and other columns) of the site's events.
        fences: fence_id, name, version_time of the site's fence versions.
        period: First and last position of the site.
    """
    named = events.dropna(subset=["fence_name"]).sort_values(["time", "fence_name"])
    runs = find_runs(named)
    segments = build_segments(runs, fences, period)
    periods = resolve_versions(segments, fences)
    periods["n_events"] = count_events(periods, events["time"])
    findings = (
        find_ambiguous_periods(periods),
        find_silent_stretches(segments, named["time"]),
        find_versions_after_events(named, fences),
        find_unused_fences(named, fences),
        find_fences_without_polygon(named, fences),
    )
    return FenceTimeline(periods, tuple(finding for finding in findings if finding.count))


# ┌────────────────────────────────────────────────────────────┐
# │ Runs and switches  « the events tell the story »           │
# └────────────────────────────────────────────────────────────┘


def find_runs(named: pd.DataFrame) -> list[Run]:
    """Runs of events naming one fence; events of the previous fence during a switch join it."""
    sync = pd.Timedelta(hours=FENCE_SYNC_OVERLAP_HOURS)
    runs: list[Run] = []
    for time, name in zip(named["time"], named["fence_name"], strict=True):
        if runs and runs[-1].name == name:
            runs[-1].extend(time)
        elif len(runs) > 1 and runs[-2].name == name and time - runs[-1].first <= sync:
            runs[-2].extend(time)
        else:
            runs.append(Run(name, time, time))
    return runs


def build_segments(runs: list[Run], fences: pd.DataFrame, period: Period) -> list[Segment]:
    """Unknown, switching and clear stretches covering ``period`` without gaps."""
    segments = []
    held_from, held_name = period[0], None
    for k, run in enumerate(runs):
        evidence_end = runs[k - 1].last if k else period[0]
        start, end = find_switch(run, evidence_end, fences)
        if not k and start == period[0]:
            start = run.first  # nothing dates the first fence before its first event
        start = max(start, held_from)
        end = max(end, start)
        saved = fences.loc[fences["version_time"].between(evidence_end, end), "name"]
        candidates = tuple(sorted({run.name, *saved, *([held_name] if held_name else [])}))
        if held_name:
            segments.append(Segment(held_from, start, FenceStatus.CLEAR, held_name))
        else:
            segments.append(Segment(held_from, start, FenceStatus.UNKNOWN, candidates=candidates))
        segments.append(Segment(start, end, FenceStatus.SWITCHING, candidates=candidates))
        held_from, held_name = end, run.name
    last_event = max((run.last for run in runs), default=period[0])
    held = Segment(held_from, period[1], FenceStatus.CLEAR, held_name)
    segments.extend(build_tail(held, last_event))
    return clip_segments(segments, period)


def build_tail(held: Segment, last_event: pd.Timestamp) -> list[Segment]:
    """After the last switch: the last fence for ``FENCE_SILENT_DAYS`` past its last event."""
    if held.name is None:
        return [replace(held, status=FenceStatus.UNKNOWN)]
    silent = pd.Timedelta(days=FENCE_SILENT_DAYS)
    held_until = min(held.end, max(held.start, last_event + silent))
    return [
        replace(held, end=held_until),
        Segment(held_until, held.end, FenceStatus.UNKNOWN, candidates=(held.name,)),
    ]


def clip_segments(segments: list[Segment], period: Period) -> list[Segment]:
    """Segments cut to ``period``; one zero-length segment if the period has no length."""

    def clip(time: pd.Timestamp) -> pd.Timestamp:
        return min(max(time, period[0]), period[1])

    clipped = [replace(s, start=clip(s.start), end=clip(s.end)) for s in segments]
    kept = [segment for segment in clipped if segment.end > segment.start]
    covering = [s for s in segments if s.start <= period[0] < s.end] or segments[-1:]
    return kept or [replace(covering[0], start=period[0], end=period[1])]


def find_switch(run: Run, evidence_end: pd.Timestamp, fences: pd.DataFrame) -> Period:
    """Window in which ``run``'s fence took over from the fence last seen at ``evidence_end``."""
    if evidence_end > run.first:
        return run.first, evidence_end
    versions = fences.loc[fences["name"] == run.name, "version_time"]
    saved = versions[(versions > evidence_end) & (versions <= run.first)]
    return (saved.min() if len(saved) else evidence_end), run.first


# ┌────────────────────────────────────────────────────────────┐
# │ Versions and counts  « which polygon, how many events »    │
# └────────────────────────────────────────────────────────────┘


def resolve_versions(segments: list[Segment], fences: pd.DataFrame) -> pd.DataFrame:
    """Periods with the active version; clear stretches split where a version was saved."""
    rows = []
    for segment in segments:
        versions = fences[fences["name"] == segment.name].sort_values(["version_time", "fence_id"])
        times = versions["version_time"]
        inner = times[(times > segment.start) & (times < segment.end)]
        cuts = [segment.start, *inner.drop_duplicates(), segment.end]
        for start, end in zip(cuts[:-1], cuts[1:], strict=True):
            saved = versions[times <= start]
            active = saved if len(saved) else versions
            fence_id = active["fence_id"].iloc[-1 if len(saved) else 0] if len(active) else None
            rows.append((start, end, segment.status, segment.name, fence_id, segment.candidates))
    periods = pd.DataFrame(rows, columns=list(PERIOD_COLUMNS[:-1]))
    return periods.astype({"fence_id": "Int64"})


def count_events(periods: pd.DataFrame, times: pd.Series) -> np.ndarray:
    """Events per period; the last period includes its end, later events count nowhere."""
    values = to_utc_ns(times)
    index = np.searchsorted(to_utc_ns(periods["start_time"]), values, side="right") - 1
    ends = to_utc_ns(periods["end_time"])
    is_counted = (index >= 0) & (values <= ends[np.clip(index, 0, None)])
    return np.bincount(index[is_counted], minlength=len(periods))


# ┌────────────────────────────────────────────────────────────┐
# │ Findings  « what the user should check »                   │
# └────────────────────────────────────────────────────────────┘


def find_ambiguous_periods(periods: pd.DataFrame) -> Finding:
    """Stretches without a known fence, longer than overnight quiet explains."""
    hours = (periods["end_time"] - periods["start_time"]).dt.total_seconds() / SECONDS_PER_HOUR
    long = periods.assign(hours=hours)[
        (periods["status"] != FenceStatus.CLEAR) & (hours > FENCE_AMBIGUOUS_HOURS)
    ].sort_values("hours", ascending=False)
    examples = tuple(
        {
            "start_at": row.start_time.isoformat(),
            "end_at": row.end_time.isoformat(),
            "hours": round(row.hours, 1),
            "candidates": ", ".join(row.candidates) or "-",
        }
        for row in long.head(N_REPORT_EXAMPLES).itertuples()
    )
    return Finding("ambiguous_fence_periods", len(long), examples, {"hours": FENCE_AMBIGUOUS_HOURS})


def find_silent_stretches(segments: list[Segment], times: pd.Series) -> Finding:
    """Clear stretches without any event for days: the fence is only assumed."""
    limit = pd.Timedelta(days=FENCE_SILENT_DAYS)
    found = []
    for segment in (s for s in segments if s.status == FenceStatus.CLEAR):
        inside = times[(times > segment.start) & (times < segment.end)]
        marks = pd.Series([segment.start, *inside, segment.end])
        gaps = marks.diff()
        for k in np.flatnonzero((gaps > limit).to_numpy()):
            found.append((gaps.iloc[k], segment.name, marks.iloc[k - 1], marks.iloc[k]))
    found.sort(key=lambda item: item[0], reverse=True)
    examples = tuple(
        {
            "name": name,
            "start_at": start.isoformat(),
            "end_at": end.isoformat(),
            "days": round(gap.total_seconds() / SECONDS_PER_HOUR / HOURS_PER_DAY, 1),
        }
        for gap, name, start, end in found[:N_REPORT_EXAMPLES]
    )
    return Finding("silent_fences", len(found), examples, {"days": FENCE_SILENT_DAYS})


def find_versions_after_events(named: pd.DataFrame, fences: pd.DataFrame) -> Finding:
    """Fences named by events before their first saved version."""
    first_event = named.groupby("fence_name")["time"].min()
    first_version = fences.groupby("name")["version_time"].min()
    both = pd.concat({"event": first_event, "version": first_version}, axis=1).dropna()
    late = both[both["version"] > both["event"]]
    examples = tuple(
        {"name": name, "first_at": row.event.isoformat(), "version_at": row.version.isoformat()}
        for name, row in late.head(N_REPORT_EXAMPLES).iterrows()
    )
    return Finding("version_after_events", len(late), examples)


def find_unused_fences(named: pd.DataFrame, fences: pd.DataFrame) -> Finding:
    """Fences no event names: never active, or active without any cue."""
    versions = fences.groupby("name").size()
    unused = versions[~versions.index.isin(named["fence_name"])]
    examples = tuple(
        {"name": name, "versions": int(count)}
        for name, count in unused.head(N_REPORT_EXAMPLES).items()
    )
    return Finding("unused_fences", len(unused), examples)


def find_fences_without_polygon(named: pd.DataFrame, fences: pd.DataFrame) -> Finding:
    """Fences events name but no saved version has: their positions get no place."""
    counts = named["fence_name"].value_counts()
    missing = counts[~counts.index.isin(fences["name"])]
    examples = tuple(
        {"name": name, "events": int(count)}
        for name, count in missing.head(N_REPORT_EXAMPLES).items()
    )
    return Finding("fences_without_polygon", len(missing), examples)
