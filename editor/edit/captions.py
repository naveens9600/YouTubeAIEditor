"""Transcript corrections and phrase-caption grouping."""

from __future__ import annotations

from editor.timeline import Caption, Word

PUNCT = ".,!?…\"'"


def _norm(w: str) -> str:
    return w.strip(PUNCT).lower()


def apply_corrections(words: list[dict], corrections: list[dict]) -> tuple[list[dict], list[str]]:
    """Each correction: {"find": "GEO Cloud Game", "replace": "JioGames Cloud"}.

    Matches whole word sequences (case-insensitive); replacement words share the
    matched time span evenly. Returns new words and a log of applied fixes."""
    out = list(words)
    log = []
    for c in corrections:
        find = [_norm(x) for x in c["find"].split()]
        repl = c["replace"].split()
        i, hits = 0, 0
        while i <= len(out) - len(find):
            if [_norm(w["word"]) for w in out[i:i + len(find)]] == find:
                s, e = out[i]["start"], out[i + len(find) - 1]["end"]
                step = (e - s) / max(len(repl), 1)
                new = [{"word": r, "start": round(s + k * step, 3), "end": round(s + (k + 1) * step, 3),
                        "prob": 1.0, "corrected": True} for k, r in enumerate(repl)]
                out[i:i + len(find)] = new
                i += len(new)
                hits += 1
            else:
                i += 1
        log.append(f"{c['find']!r} -> {c['replace']!r}: {hits}x")
    return out, log


def group_captions(words: list[Word], *, max_words: int = 4, max_chars: int = 22,
                   max_gap: float = 0.35, min_dur: float = 0.45, breaks: set[int] | None = None) -> list[Caption]:
    """Greedy phrase grouping. `breaks` = word indices that must start a new caption."""
    breaks = breaks or set()
    groups: list[list[Word]] = []
    cur: list[Word] = []
    for i, w in enumerate(words):
        text_len = sum(len(x.text) + 1 for x in cur) + len(w.text)
        if cur and (len(cur) >= max_words or text_len > max_chars or i in breaks
                    or w.start - cur[-1].end > max_gap):
            groups.append(cur)
            cur = []
        cur.append(w)
    if cur:
        groups.append(cur)

    caps = []
    for k, g in enumerate(groups):
        start, end = g[0].start, g[-1].end
        nxt = groups[k + 1][0].start if k + 1 < len(groups) else None
        if end - start < min_dur:
            end = min(start + min_dur, nxt) if nxt else start + min_dur
        if nxt is not None and nxt - end < 0.15:   # avoid flicker between captions
            end = nxt
        if end - start < 0.05:                      # degenerate (overlapping input): merge into previous
            if caps:
                caps[-1].words.extend(g)
                caps[-1].end = max(caps[-1].end, round(start + 0.05, 3))
            continue
        caps.append(Caption(start=start, end=round(end, 3), words=g))
    return caps
