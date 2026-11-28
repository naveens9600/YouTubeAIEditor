"""Rough-cut preview with FFmpeg only (no Remotion): checks cuts, timing, captions.

Shows: jump cuts with 10 ms audio fades, proof images in their approximate region,
captions/titles at their planned positions, and a layout label. 540x960 @ 30 fps.
"""

from __future__ import annotations

from pathlib import Path

from editor.edit import geometry as geo
from editor.media import console, run
from editor.project import Project, read_json
from editor.timeline import Timeline

W, H = 540, 960


def _ass_time(t: float) -> str:
    cs = int(round(t * 100))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h}:{m:02}:{s:02}.{cs:02}"


def _ass_escape(s: str) -> str:
    return s.replace("\\", "\\\\").replace("{", "(").replace("}", ")")


def write_ass(tl: Timeline, path: Path) -> None:
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Nirmala UI,36,&H00FFFFFF,&H0000D4FF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,4,1,5,10,10,10,1
Style: Title,Nirmala UI,46,&H00FFFFFF,&H0000D4FF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,5,2,5,10,10,10,1
Style: Label,Consolas,16,&H0000FFFF,&H0000FFFF,&H00000000,&H96000000,0,0,0,0,100,100,0,0,3,2,0,7,6,6,6,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    for c in tl.captions:
        txt = " ".join("{\\c&H00D4FF&}" + _ass_escape(w.text) + "{\\c&HFFFFFF&}" if w.emphasis else _ass_escape(w.text)
                       for w in c.words)
        ev.append(f"Dialogue: 1,{_ass_time(c.start)},{_ass_time(c.end)},Cap,,0,0,0,,{{\\pos({W // 2},{int(c.y * H)})}}{txt}")
    colors = {"default": "&H00D4FF&", "success": "&H5EC522&", "warning": "&H2E1DE1&", "brand": "&H5EC522&"}
    for t in tl.titles:
        sec = f"\\N{{\\c{colors[t.variant]}}}{_ass_escape(t.secondary)}" if t.secondary else ""
        ev.append(f"Dialogue: 2,{_ass_time(t.start)},{_ass_time(t.end)},Title,,0,0,0,,"
                  f"{{\\pos({W // 2},{int(t.y * H)})}}{_ass_escape(t.primary)}{sec}")
    for c in tl.layouts:
        lab = f"{c.layout}{' | ' + c.note if c.note else ''}"
        ev.append(f"Dialogue: 3,{_ass_time(c.start)},{_ass_time(c.end)},Label,,0,0,0,,{_ass_escape(lab)}")
        for h in c.highlights:
            ev.append(f"Dialogue: 3,{_ass_time(h.start)},{_ass_time(c.end)},Label,,0,0,0,,"
                      f"{{\\an9\\pos({W - 6},6)}}HIGHLIGHT: {_ass_escape(h.label or '')}")
    for s in tl.sfx:
        ev.append(f"Dialogue: 3,{_ass_time(s.t)},{_ass_time(s.t + 0.4)},Label,,0,0,0,,"
                  f"{{\\an1\\pos(6,{H - 6})}}SFX {s.kind}")
    path.write_text(head + "\n".join(ev) + "\n", encoding="utf-8-sig")


def rough_cut(proj: Project) -> Path:
    tl = Timeline.model_validate(read_json(proj.dir / "timeline.json"))
    src = proj.dir / tl.source.path
    work = proj.work
    write_ass(tl, work / "rough.ass")

    inputs = ["-i", str(src)]
    assets: dict[str, int] = {}
    for c in tl.layouts:
        if c.asset and c.asset not in assets:
            assets[c.asset] = len(assets) + 1
            inputs += ["-loop", "1", "-i", str(proj.dir / c.asset)]

    f = []
    n = len(tl.segments)
    for i, s in enumerate(tl.segments):
        d = s.src_end - s.src_start
        f.append(f"[0:v]trim={s.src_start}:{s.src_end},setpts=PTS-STARTPTS,fps={tl.canvas.fps},"
                 f"scale={W}:{H},setsar=1[v{i}]")
        f.append(f"[0:a]atrim={s.src_start}:{s.src_end},asetpts=PTS-STARTPTS,"
                 f"afade=t=in:d=0.01,afade=t=out:st={max(0, d - 0.01):.3f}:d=0.01[a{i}]")
    f.append("".join(f"[v{i}][a{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=1[base][aout]")

    last = "base"
    for k, c in enumerate(tl.layouts):
        if not c.asset:
            if c.layout == "graphic_card":
                f.append(f"[{last}]drawbox=x=0:y=0:w=iw:h=ih:color=0xFAF9FA@0.92:t=fill:"
                         f"enable='between(t,{c.start},{c.end})'[l{k}]")
                last = f"l{k}"
            continue
        aw, ah = c.asset_size
        region = geo.asset_region(c.layout)
        rect = (geo.cover_placement(aw, ah, region, W, H, c.asset_focus)
                if c.layout in ("fullscreen_proof", "split_proof") else geo.contain_placement(aw, ah, region, W, H))
        x, y, w, h = int(rect[0] * W), int(rect[1] * H), int(rect[2] * W) // 2 * 2, int(rect[3] * H) // 2 * 2
        rx, ry, rw, rh = (int(region[0] * W), int(region[1] * H), int(region[2] * W), int(region[3] * H))
        idx = assets[c.asset]
        # Crop overflowing cover images to their region.
        cx, cy = max(0, rx - x), max(0, ry - y)
        cw, ch = min(w - cx, rw), min(h - cy, rh)
        f.append(f"[{idx}:v]scale={w}:{h},crop={cw}:{ch}:{cx}:{cy},setsar=1[img{k}]")
        if c.layout == "proof_with_bubble":
            f.append(f"[{last}]drawbox=x=0:y=0:w=iw:h=ih:color=0xFAF9FA@0.95:t=fill:"
                     f"enable='between(t,{c.start},{c.end})'[bg{k}]")
            last = f"bg{k}"
        f.append(f"[{last}][img{k}]overlay={max(x, rx)}:{max(y, ry)}:enable='between(t,{c.start},{c.end})'[l{k}]")
        last = f"l{k}"
    f.append(f"[{last}]subtitles=rough.ass[vout]")

    out = proj.output / "rough_cut.mp4"
    console.print(f"[cyan]Rendering rough cut[/] ({tl.duration:.1f}s)...")
    run(["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(f), "-map", "[vout]", "-map", "[aout]",
         "-t", f"{tl.duration:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
         "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(out)], cwd=work)
    return out
