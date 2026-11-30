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


def apply_demos(keeps: list[tuple[float, float]], demos: list[dict]) -> list[tuple[float, float, float, bool]]:
    """Merge demo ranges (kept whole, sped up, voice muted) into the silence-trimmed keeps.

    demos: [{"src": [a, b], "speed": 4.0, "mute": true}]. Returns (start, end, speed, mute) runs."""
    if not demos:
        return [(s, e, 1.0, False) for s, e in keeps]
    demos = sorted(demos, key=lambda d: d["src"][0])
    out: list[tuple[float, float, float, bool]] = []
    for s, e in keeps:
        cur = s
        for d in demos:
            a, b = d["src"]
            if b <= cur or a >= e:
                continue
            if a > cur:
                out.append((cur, a, 1.0, False))
            cur = max(cur, b)
        if cur < e:
            out.append((cur, e, 1.0, False))
    for d in demos:   # demo ranges themselves, even where they were silence
        out.append((d["src"][0], d["src"][1], float(d.get("speed", 4.0)), bool(d.get("mute", True))))
    out.sort()
    merged: list[tuple[float, float, float, bool]] = []
    for r in out:
        if merged and r[0] < merged[-1][1] - 1e-6:          # overlap: demo wins
            if r[2] != 1.0:
                prev = merged.pop()
                if r[0] - prev[0] > 0.05:
                    merged.append((prev[0], r[0], prev[2], prev[3]))
                merged.append(r)
            else:
                if r[1] > merged[-1][1]:
                    merged.append((merged[-1][1], r[1], r[2], r[3]))
            continue
        merged.append(r)
    return [(round(a, 3), round(b, 3), sp, mu) for a, b, sp, mu in merged if b - a >= 0.08]


def place(keeps) -> list[Segment]:
    segs, t = [], 0.0
    for k in keeps:
        s, e = k[0], k[1]
        speed = k[2] if len(k) > 2 else 1.0
        mute = k[3] if len(k) > 3 else False
        d = (e - s) / speed
        segs.append(Segment(src_start=s, src_end=e, out_start=round(t, 3), out_end=round(t + d, 3),
                            speed=speed, mute=mute))
        t += d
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
            return round(s.out_start + (t - s.src_start) / s.speed, 3)
        # t fell inside a removed gap -> snap to the next kept segment start
        return self.segs[i + 1].out_start if i + 1 < len(self.segs) else self.duration

    def cut_points(self) -> list[float]:
        return [s.out_start for s in self.segs[1:]]

    def to_src(self, t: float) -> float:
        """Inverse map: output time -> source time."""
        for s in self.segs:
            if s.out_start <= t <= s.out_end:
                return s.src_start + (t - s.out_start) * s.speed
        return self.segs[-1].src_end if self.segs else 0.0
