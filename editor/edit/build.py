"""Build timeline.json from analysis + style + (Claude-written) edit_plan.json.

Inputs (project folder):
  work/analysis/*.json   from `yte analyze`
  corrections.json       transcript fixes (optional)
  edit_plan.json         creative decisions in SOURCE time (optional; without it
                         you get a talking-head-only edit with captions + zooms)
Output:
  timeline.json          validated render spec (output time)
  work/timeline_report.md  pacing/safety report + caption review list
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image

from editor.edit import geometry as geo
from editor.edit.captions import apply_corrections, group_captions
from editor.edit.cuts import TimeMap, keep_segments, place, quiet_ranges
from editor.grade import auto_grade
from editor.media import console
from editor.project import ROOT, Project, read_json, write_json
from editor.timeline import (AudioSettings, Canvas, Caption, ExportSettings, Highlight, LayoutClip, Music, Sfx,
                             SourceInfo, Timeline, Title, Word, Zoom)


def media_snr(audio: dict) -> float:
    """Denoise only when the recording is actually noisy (style: SNR < 30 dB)."""
    return float(audio.get("snr_estimate_db", 99))

CAPTION_H = 0.07
TITLE_H = 0.11
ZOOM_CYCLE = [1.0, 1.14, 1.06, 1.2]


def load_style(style_id: str) -> dict:
    return read_json(ROOT / "styles" / f"{style_id}.json")


def _grade(proj: Project, vsum: dict, plan: dict) -> dict:
    """Auto grade -> calibrate on 4 analysis frames -> apply plan overrides. Cached by inputs."""
    from editor.grade import Grade, calibrate

    overrides = plan.get("grade", {})
    cache = proj.work / "grade.json"
    key = {"vsum": vsum, "overrides": overrides, "v": 2}
    if cache.exists():
        c = read_json(cache)
        if c.get("key") == key:
            return c["grade"]
    g = auto_grade(vsum)
    frames = sorted((proj.work / "analysis" / "frames").glob("f_*.jpg"))
    full = [proj.work / "grade_cal" / f"src_{i}.png" for i in range(4)]
    if frames:
        from editor.media import run
        full[0].parent.mkdir(parents=True, exist_ok=True)
        dur = read_json(proj.work / "media.json")["duration"]
        src = proj.dir / proj.load()["sources"][0]
        for i, p in enumerate(full):
            t = dur * (i + 0.5) / len(full)
            run(["ffmpeg", "-y", "-ss", f"{t:.2f}", "-i", str(src), "-frames:v", "1",
                 "-vf", "scale=540:960:in_range=auto:out_range=tv,format=yuv420p", str(p)])
        g = calibrate(g, full, proj.work / "grade_cal")
    g = Grade(**{**g.model_dump(), **overrides})
    write_json(cache, {"key": key, "grade": g.model_dump()})
    return g.model_dump()


def _crop_asset(proj: Project, path: Path, crop: list[float]) -> tuple[str, tuple[int, int]]:
    """Crop a B-roll image to its useful area; cached under work/assets/."""
    img = Image.open(path).convert("RGB")
    W, H = img.size
    x, y, w, h = crop
    box = (round(x * W), round(y * H), round((x + w) * W), round((y + h) * H))
    tag = "_".join(str(int(v * 1000)) for v in crop)
    out = proj.work / "assets" / f"{path.stem}_crop_{tag}.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    if not out.exists():
        img.crop(box).save(out)
    return str(out.relative_to(proj.dir)).replace("\\", "/"), (box[2] - box[0], box[3] - box[1])


def _snap(t: float, points: list[float], tol: float) -> float:
    best = min(points, key=lambda p: abs(p - t), default=None)
    return best if best is not None and abs(best - t) <= tol else t


def build(proj: Project) -> Timeline:
    cfg = proj.load()
    a = proj.work / "analysis"
    media = read_json(proj.work / "media.json")
    audio = read_json(a / "audio.json")
    transcript = read_json(a / "transcript.json")
    vsum = read_json(a / "visual.json")["summary"]
    plan = read_json(proj.dir / "edit_plan.json") if (proj.dir / "edit_plan.json").exists() else {}
    corrections = read_json(proj.dir / "corrections.json") if (proj.dir / "corrections.json").exists() else []
    style = load_style(plan.get("style", cfg.get("style", "tamil-tech-mix")))
    pace, canvas_cfg = style["pacing"], style["canvas"]
    cw, ch, fps = canvas_cfg["width"], canvas_cfg["height"], canvas_cfg["fps"]
    warnings: list[str] = []

    # ---- words + corrections ------------------------------------------------
    raw_words = [w for s in transcript["segments"] for w in s["words"]]
    seg_first_idx, n = set(), 0
    for s in transcript["segments"]:
        seg_first_idx.add(n)
        n += len(s["words"])
    words, corr_log = apply_corrections(raw_words, corrections)
    if len(words) != len(raw_words):
        seg_first_idx = set()   # indices shifted; fall back to gap-based breaks
        for i in range(1, len(words)):
            if any(abs(words[i]["start"] - s["start"]) < 0.01 for s in transcript["segments"]):
                seg_first_idx.add(i)

    # ---- cuts -----------------------------------------------------------------
    quiet = quiet_ranges(audio["envelope_db"], audio["envelope_hz"], audio["silence_threshold_dbfs"],
                         pace["trim_gaps_longer_than_s"])
    keeps = keep_segments(media["duration"], quiet, speech_start=words[0]["start"], speech_end=words[-1]["end"],
                          pad=pace["keep_breath_s"])
    segments = place(keeps)
    tm = TimeMap(segments)
    dur = round(tm.duration, 3)
    cuts = tm.cut_points()

    # ---- captions -------------------------------------------------------------
    emph = {e.lower() for e in plan.get("emphasis_words", [])}
    out_words = []
    for w in words:
        s, e = tm(w["start"]), tm(w["end"])
        if e - s < 0.04:
            e = s + 0.04
        out_words.append(Word(start=s, end=round(e, 3), text=w["word"],
                              emphasis=w["word"].strip(".,!?").lower() in emph))
    cap_cfg = style["captions"]
    captions = group_captions(out_words, max_words=cap_cfg["words_per_caption"][1],
                              max_chars=cap_cfg["max_chars_per_line"] + 4, breaks=seg_first_idx)

    # ---- layouts from plan beats ---------------------------------------------
    face = {"cx": vsum["face_cx_median"], "cy": vsum["face_cy_median"], "h": vsum["face_h_median"],
            "w": vsum.get("face_w_median", vsum["face_h_median"] * 9 / 16)}
    sw, sh = media["width"], media["height"]
    beats = sorted(plan.get("beats", []), key=lambda b: b["src"][0])
    clips: list[LayoutClip] = []
    t = 0.0
    tol = 0.3

    def head(start: float, end: float):
        if end - start > 0.05:
            clips.append(LayoutClip(start=round(start, 3), end=round(end, 3), layout="talking_head_full"))

    for b in beats:
        bs = _snap(tm(b["src"][0]), cuts + [0.0], tol)
        be = _snap(tm(b["src"][1]), cuts + [dur], tol)
        bs, be = max(bs, t), min(be, dur)
        # Never leave a sliver of face between beats / at the very start or end.
        if bs - t < pace["min_shot_s"]:
            bs = t
        if dur - be < pace["min_shot_s"]:
            be = dur
        if be - bs < pace["min_shot_s"]:
            warnings.append(f"beat {b['src']} too short after cuts; skipped")
            continue
        head(t, bs)
        clip = LayoutClip(start=round(bs, 3), end=round(be, 3), layout=b["layout"],
                          transition_in=b.get("transition_in", "whip_blur"), note=b.get("note"),
                          card_bg=b.get("card_bg"))
        if b.get("asset"):
            p = proj.dir / b["asset"]
            if not p.exists():
                raise FileNotFoundError(f"Beat asset missing: {p}")
            clip.asset = b["asset"]
            clip.asset_size = Image.open(p).size
            crop = b.get("crop")   # optional normalized [x, y, w, h] of the useful part
            if crop:
                clip.asset, clip.asset_size = _crop_asset(proj, p, crop)
                cx_, cy_, cw_, ch_ = crop
                for h in b.get("highlights", []):
                    x_, y_, w_, h_ = h["rect"]
                    h["rect"] = [round((x_ - cx_) / cw_, 4), round((y_ - cy_) / ch_, 4),
                                 round(w_ / cw_, 4), round(h_ / ch_, 4)]
            clip.asset_focus = tuple(b.get("focus", (0.5, 0.5)))
            clip.ken_burns = tuple(b.get("ken_burns", style["motion"]["ken_burns_scale"]))
            clip.region = geo.asset_region(clip.layout)
            clip.asset_rect = tuple(round(v, 4) for v in (
                geo.cover_placement(*clip.asset_size, clip.region, cw, ch, clip.asset_focus)
                if clip.layout in ("fullscreen_proof", "split_proof")
                else geo.contain_placement(*clip.asset_size, clip.region, cw, ch)))
            for h in b.get("highlights", []):
                hs = max(clip.start, tm(h["src_at"])) if "src_at" in h else clip.start + 0.25
                clip.highlights.append(Highlight(rect=tuple(h["rect"]), start=round(hs, 3), end=clip.end,
                                                 color=style["highlight_box"]["color"], label=h.get("label")))
        if clip.layout == "split_proof":
            clip.video_crop = geo.split_face_crop(face, sw, sh, cw, ch)
        if clip.layout in ("proof_with_bubble", "graphic_card"):
            clip.bubble = geo.bubble_rect(cw, ch, clip.layout)
            clip.video_crop = geo.bubble_face_crop(face, sw, sh)
        clips.append(clip)
        t = be
    head(t, dur)
    # first clip never gets a transition
    if clips:
        clips[0].transition_in = "cut"
    for i, c in enumerate(clips):
        if c.layout == "talking_head_full" and i > 0 and c.transition_in == "cut":
            c.transition_in = "whip_blur" if clips[i - 1].layout != "talking_head_full" else "cut"

    # ---- zooms on talking-head clips -----------------------------------------
    zooms: list[Zoom] = []
    origin = (round(face["cx"], 3), round(face["cy"], 3))
    k = 0
    emph_times = [w.start for w in out_words if w.emphasis]
    for c in clips:
        if c.layout != "talking_head_full":
            continue
        pts = sorted({c.start, *[p for p in cuts if c.start + 0.4 < p < c.end - 0.4],
                      *[p for p in emph_times if c.start + 0.4 < p < c.end - 0.4]})
        # subdivide long stretches so nothing is static beyond the target
        target = pace["visual_change_every_s"][1]
        filled = []
        for i, p in enumerate(pts):
            nxt = pts[i + 1] if i + 1 < len(pts) else c.end
            filled.append(p)
            gap = nxt - p
            if gap > target:
                steps = int(gap // target)
                filled += [round(p + gap * (j + 1) / (steps + 1), 3) for j in range(steps)]
        filled = sorted(set(filled))
        # drop points closer than min shot
        pruned = []
        for p in filled:
            if not pruned or p - pruned[-1] >= 0.9:
                pruned.append(p)
        for i, p in enumerate(pruned):
            e = pruned[i + 1] if i + 1 < len(pruned) else c.end
            s = ZOOM_CYCLE[k % len(ZOOM_CYCLE)]
            k += 1
            # Long holds get a slow push so the frame keeps breathing.
            to = round(s * 1.04, 3) if e - p > 2.2 else s
            zooms.append(Zoom(start=round(p, 3), end=round(e, 3), scale_from=s, scale_to=to, origin=origin,
                              ease="smooth" if to != s else "cut"))

    # ---- titles ---------------------------------------------------------------
    titles = []
    bounds = [c.start for c in clips] + [dur]
    for tt in plan.get("titles", []):
        # Titles change together with the layout when they are close to a boundary.
        s, e = _snap(tm(tt["src"][0]), bounds, 0.3), _snap(tm(tt["src"][1]), bounds, 0.3)
        if e - s < 0.4:
            e = s + 0.8
        titles.append(Title(start=round(s, 3), end=round(min(e, dur), 3), primary=tt["primary"],
                            secondary=tt.get("secondary"), variant=tt.get("variant", "default")))

    # ---- placement: titles & captions avoid face / highlights / bubble -------
    def clip_at(time: float) -> LayoutClip:
        return next((c for c in clips if c.start <= time < c.end), clips[-1])

    def zoom_at(time: float) -> float:
        z = next((z for z in zooms if z.start <= time < z.end), None)
        return max(z.scale_from, z.scale_to) if z else 1.0

    def protected(time: float) -> list[tuple]:
        c = clip_at(time)
        rects = []
        if c.layout == "talking_head_full":
            s = zoom_at(time)
            fw, fh = face["w"] * 1.5 * s, face["h"] * 1.25 * s
            ox, oy = origin
            cx, cy = ox + (face["cx"] - ox) * s, oy + (face["cy"] - oy) * s
            rects.append((cx - fw / 2, cy - fh / 2, fw, fh))
        elif c.layout == "split_proof" and c.video_crop:
            x, y, w, h = c.video_crop
            fx, fy = (face["cx"] - x) / w, (face["cy"] - y) / h
            fw, fh = face["w"] / w * 1.4, face["h"] / h * (1 - geo.SPLIT_Y) * 1.3
            rects.append((fx - fw / 2, geo.SPLIT_Y + fy * (1 - geo.SPLIT_Y) - fh / 2, fw, fh))
        if c.bubble:
            rects.append(c.bubble)
        if c.asset and c.asset_size:
            place_r = geo.cover_placement(*c.asset_size, geo.asset_region(c.layout), cw, ch, c.asset_focus) \
                if c.layout in ("fullscreen_proof", "split_proof") else \
                geo.contain_placement(*c.asset_size, geo.asset_region(c.layout), cw, ch)
            for h in c.highlights:
                if h.start <= time + 0.5:
                    rects.append(geo.to_canvas(h.rect, place_r))
        return rects

    # Split captions that straddle a layout change so they don't jump mid-phrase.
    split_caps: list[Caption] = []
    for cap in captions:
        # A boundary just inside the edges: nudge the caption so it lives in one layout only.
        for b in bounds[1:-1]:
            if cap.start < b <= cap.start + 0.15 and cap.end - b > 0.3:
                cap.start = b
            elif cap.end - 0.15 <= b < cap.end and b - cap.start > 0.3:
                cap.end = b
        cut_at = next((b for b in bounds[1:-1] if cap.start + 0.15 < b < cap.end - 0.15), None)
        left = [w for w in cap.words if cut_at is not None and w.start < cut_at]
        right = [w for w in cap.words if cut_at is not None and w.start >= cut_at]
        if cut_at is None or not left or not right:
            split_caps.append(cap)
            continue
        split_caps.append(Caption(start=cap.start, end=cut_at, words=left))
        split_caps.append(Caption(start=cut_at, end=cap.end, words=right))
    captions = split_caps

    safe = style["safe_zones"]
    y_max = 1 - safe["bottom"] - CAPTION_H / 2
    def protected_span(s: float, e: float) -> list[tuple]:
        times = {s, (s + e) / 2, max(s, e - 0.05), *[c.start for c in clips if s < c.start < e]}
        return [r for tm_ in times for r in protected(tm_)]

    for title in titles:
        prot = protected_span(title.start, title.end)
        for y in (0.16, 0.42, 0.50, 0.30):
            r = (0.08, y - TITLE_H / 2, 0.79, TITLE_H)
            if not any(geo.overlaps(r, p) for p in prot):
                title.y = y
                break
        else:
            warnings.append(f"title '{title.primary}' @ {title.start}s overlaps protected area")

    # Candidates: (y, x_centre, width). Narrow ones sit beside the face bubble and may wrap.
    full = lambda y: (y, 0.5, 0.81)  # noqa: E731
    by_layout = {"talking_head_full": [full(0.66), full(0.74), full(0.58)],
                 "split_proof": [full(geo.SPLIT_Y), full(0.48), full(0.62)],
                 "fullscreen_proof": [full(0.72), full(0.62), full(0.30)],
                 "proof_with_bubble": [(0.70, 0.645, 0.45), full(0.72), full(0.30)],
                 "graphic_card": [full(0.74), full(0.70)]}
    for cap in captions:
        # Place by the layout the caption mostly lives in (a caption may start a few frames
        # before a cut it wasn't split at).
        mid = (cap.start + cap.end) / 2
        c = clip_at(mid)
        prot = protected(mid) + protected(cap.start) * (clip_at(cap.start) is c) + \
            [(0.08, t.y - TITLE_H / 2, 0.79, TITLE_H)
                                       for t in titles if t.start < cap.end and t.end > cap.start]
        for y, x, w in by_layout[c.layout]:
            hgt = CAPTION_H * (1.8 if w < 0.6 else 1.0)
            r = (x - w / 2, y - hgt / 2, w, hgt)
            if y + hgt / 2 <= 1 - safe["bottom"] and not any(geo.overlaps(r, p) for p in prot):
                cap.y, cap.x, cap.w = y, x, w
                break
        else:
            cap.y, cap.x, cap.w = by_layout[c.layout][0]
            warnings.append(f"caption @ {cap.start}s '{' '.join(w.text for w in cap.words)}' overlaps protected area")

    # ---- SFX --------------------------------------------------------------------
    sfx_cfg = style["audio"]["sfx"]
    cand: list[tuple[int, Sfx]] = []
    for s in plan.get("sfx", []):
        cand.append((0, Sfx(t=tm(s["src"]), kind=s["kind"], gain_db=s.get("gain_db", sfx_cfg["level_db"]))))
    for c in clips[1:]:
        if c.transition_in != "cut":
            # Mixer aligns the whoosh's peak to this time, so cue it exactly on the cut.
            cand.append((2, Sfx(t=round(c.start, 3), kind="whoosh", gain_db=sfx_cfg["level_db"] - 2)))
        for h in c.highlights:
            cand.append((3, Sfx(t=h.start, kind="pop", gain_db=sfx_cfg["level_db"] - 2)))
    for title in titles:
        cand.append((1, Sfx(t=title.start, kind="pop", gain_db=sfx_cfg["level_db"])))
    sfx: list[Sfx] = []
    for prio, s in sorted(cand, key=lambda x: x[0]):
        if all(abs(s.t - o.t) >= sfx_cfg["min_gap_s"] for o in sfx):
            sfx.append(s)
    sfx.sort(key=lambda s: s.t)

    # ---- report -----------------------------------------------------------------
    events = sorted({0.0, dur, *[c.start for c in clips], *[z.start for z in zooms],
                     *[t.start for t in titles], *[h.start for c in clips for h in c.highlights]})
    max_static = max((b - a for a, b in zip(events, events[1:])), default=dur)
    if max_static > pace["max_static_s"]:
        warnings.append(f"longest static stretch {max_static:.2f}s > {pace['max_static_s']}s")
    share: dict[str, float] = {}
    for c in clips:
        share[c.layout] = share.get(c.layout, 0) + (c.end - c.start) / dur
    report = {
        "source_duration": media["duration"], "output_duration": dur,
        "removed_s": round(media["duration"] - dur, 2), "jump_cuts": len(cuts),
        "layout_clips": len(clips), "layout_share": {k: round(v, 3) for k, v in share.items()},
        "visual_events": len(events) - 2, "max_static_s": round(max_static, 2),
        "captions": len(captions), "titles": len(titles), "sfx": len(sfx),
        "corrections": corr_log, "warnings": warnings,
    }

    tl = Timeline(
        project=proj.name, style=style["id"], canvas=Canvas(width=cw, height=ch, fps=fps),
        source=SourceInfo(path=cfg["sources"][0], duration=media["duration"], fps=media["fps"],
                          width=sw, height=sh, face=face),
        duration=dur, segments=segments, captions=captions, layouts=clips, zooms=zooms,
        titles=titles, sfx=sfx, export=ExportSettings(width=cw, height=ch, fps=fps), report=report,
        grade=_grade(proj, vsum, plan),
        music=Music(file=plan.get("music", {}).get("file"),
                    gain_db=style["audio"]["music"]["bed_db_under_voice"]),
        audio=AudioSettings(target_lufs=style["audio"]["target_lufs"],
                            true_peak_dbtp=style["audio"]["true_peak_dbtp"],
                            denoise=media_snr(audio) < 30),
    )
    write_json(proj.dir / "timeline.json", tl.model_dump(mode="json"))
    (proj.work / "timeline_report.md").write_text(_report_md(tl), encoding="utf-8")
    return tl


def _report_md(tl: Timeline) -> str:
    r = tl.report
    L = [f"# Timeline report: {tl.project}", "",
         f"- Duration {r['source_duration']:.2f}s → **{r['output_duration']:.2f}s** "
         f"(removed {r['removed_s']}s across {r['jump_cuts']} jump cuts)",
         f"- {r['layout_clips']} layout clips, {r['visual_events']} visual events, "
         f"longest static stretch **{r['max_static_s']}s**",
         f"- Layout share: " + ", ".join(f"{k} {v * 100:.0f}%" for k, v in r["layout_share"].items()),
         f"- {r['captions']} captions, {r['titles']} titles, {r['sfx']} SFX cues", ""]
    L += ["## Warnings", ""] + ([f"- ⚠ {w}" for w in r["warnings"]] or ["- none"]) + [""]
    L += ["## Corrections applied", ""] + [f"- {c}" for c in r["corrections"]] + [""]
    L += ["## Layout plan", "", "| Out time | Layout | Asset | Note |", "|---|---|---|---|"]
    for c in tl.layouts:
        L.append(f"| {c.start:5.2f}–{c.end:5.2f} | {c.layout} | {Path(c.asset).name if c.asset else ''} | {c.note or ''} |")
    L += ["", "## Titles", ""] + [f"- `{t.start:5.2f}–{t.end:5.2f}` **{t.primary}** {t.secondary or ''} ({t.variant}, y={t.y})"
                                  for t in tl.titles]
    L += ["", "## Captions (review these)", ""]
    for c in tl.captions:
        txt = " ".join(f"**{w.text}**" if w.emphasis else w.text for w in c.words)
        L.append(f"- `{c.start:5.2f}–{c.end:5.2f}` y={c.y:.2f} {txt}")
    return "\n".join(L) + "\n"
