"""Silence-based tightening and source<->output time mapping."""

from __future__ import annotations

from bisect import bisect_right

import numpy as np

from editor.timeline import Segment


def quiet_ranges(envelope_db: list[float], hz: int, threshold_db: float, min_dur: float) -> list[tuple[float, float]]:
    db = np.asarray(envelope_db)
    quiet = np.append(db < threshold_db, False)
    out, start = [], None
    for i, q in enumerate(quiet):
        if q and start is None:
            start = i
        elif not q and start is not None:
            s, e = start / hz, i / hz
            if e - s >= min_dur:
                out.append((s, e))
            start = None
    return out


def keep_segments(duration: float, quiet: list[tuple[float, float]], *, speech_start: float,
                  speech_end: float, pad: float = 0.06, head_pad: float = 0.12,
                  tail_pad: float = 0.25) -> list[tuple[float, float]]:
    """Remove quiet stretches (minus `pad` breathing room each side) and trim head/tail."""
    start = max(0.0, speech_start - head_pad)
    end = min(duration, speech_end + tail_pad)
    # Refine head: if the speech onset by energy is later than Whisper's, trust energy.
    for qs, qe in quiet:
        if qs <= start + 0.05 and qe > start and qe < speech_start + 0.6:
            start = max(start, qe - head_pad)
    keeps, cur = [], start
    for qs, qe in quiet:
        cs, ce = qs + pad, qe - pad
        if ce <= cs or ce <= cur or cs >= end:
            continue
        if cs > cur:
            keeps.append((cur, cs))
        cur = max(cur, ce)
    if cur < end:
        keeps.append((cur, end))
    return [(round(s, 3), round(e, 3)) for s, e in keeps if e - s >= 0.08]


def place(keeps: list[tuple[float, float]]) -> list[Segment]:
    segs, t = [], 0.0
    for s, e in keeps:
        segs.append(Segment(src_start=s, src_end=e, out_start=round(t, 3), out_end=round(t + e - s, 3)))
        t += e - s
    return segs


class TimeMap:
    """Map source time -> output time across kept segments."""

    def __init__(self, segments: list[Segment]):
        self.segs = segments
        self._starts = [s.src_start for s in segments]

    @property
    def duration(self) -> float:
        return self.segs[-1].out_end if self.segs else 0.0

    def __call__(self, t: float) -> float:
        i = bisect_right(self._starts, t) - 1
        if i < 0:
            return 0.0
        s = self.segs[i]
        if t <= s.src_end:
            return round(s.out_start + (t - s.src_start), 3)
        # t fell inside a removed gap -> snap to the next kept segment start
        return self.segs[i + 1].out_start if i + 1 < len(self.segs) else self.duration

    def cut_points(self) -> list[float]:
        return [s.out_start for s in self.segs[1:]]
