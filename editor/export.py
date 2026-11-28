"""Delivery encode: one high-quality pass to YouTube's recommended upload spec.

Video: H.264 High@4.2, yuv420p limited range, BT.709 tags, CFR, closed GOP of
       fps/2 (YouTube recommendation), 2 B-frames, CRF (default 17), preset slow.
Audio: AAC-LC 48 kHz stereo, 320 kbps.
Container: MP4 with +faststart (moov at front).
"""

from __future__ import annotations

import json
from pathlib import Path

from editor.media import console, ffprobe, run
from editor.timeline import Timeline


def _range_filter(src: Path) -> str:
    """Normalise whatever Remotion produced to limited-range BT.709 4:2:0."""
    v = next(s for s in ffprobe(src)["streams"] if s["codec_type"] == "video")
    full = v.get("color_range") == "pc" or v.get("pix_fmt", "").startswith("yuvj")
    matrix = v.get("color_space") or "bt709"
    in_m = "bt601" if matrix in ("bt470bg", "smpte170m") else "bt709"
    return (f"scale=in_range={'pc' if full else 'tv'}:out_range=tv:"
            f"in_color_matrix={in_m}:out_color_matrix=bt709,format=yuv420p")


def deliver(graphics: Path, audio: Path, tl: Timeline, out: Path) -> Path:
    e = tl.export
    gop = max(1, e.fps // 2)
    vf = _range_filter(graphics)
    console.print(f"[cyan]Delivery encode[/] H.264 High CRF {e.crf} preset {e.preset}, GOP {gop} → {out.name}")
    run(["ffmpeg", "-y", "-i", str(graphics), "-i", str(audio),
         "-map", "0:v:0", "-map", "1:a:0", "-vf", vf, "-r", str(e.fps), "-fps_mode", "cfr",
         "-c:v", "libx264", "-preset", e.preset, "-crf", str(e.crf), "-profile:v", "high", "-level:v", "4.2",
         "-g", str(gop), "-keyint_min", str(gop), "-sc_threshold", "0", "-bf", "2", "-flags", "+cgop",
         "-x264-params", "aq-mode=3",
         "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
         "-c:a", "aac", "-b:a", e.audio_bitrate, "-ar", "48000", "-ac", "2",
         "-t", f"{tl.duration:.3f}", "-movflags", "+faststart",
         "-metadata", f"title={tl.project}", "-metadata", "comment=edited with yte",
         str(out)])
    return out


def write_sidecars(tl: Timeline, out: Path) -> list[Path]:
    """Upload helpers next to the video: .srt captions (YouTube CC) and a JSON edit summary."""
    def ts(t: float) -> str:
        ms = int(round(t * 1000))
        h, ms = divmod(ms, 3_600_000)
        m, ms = divmod(ms, 60_000)
        s, ms = divmod(ms, 1000)
        return f"{h:02}:{m:02}:{s:02},{ms:03}"

    srt = out.with_suffix(".ta.srt")
    lines = []
    for i, c in enumerate(tl.captions, 1):
        lines += [str(i), f"{ts(c.start)} --> {ts(c.end)}", " ".join(w.text for w in c.words), ""]
    srt.write_text("\n".join(lines), encoding="utf-8")

    summary = out.with_suffix(".edit.json")
    summary.write_text(json.dumps({
        "project": tl.project, "style": tl.style, "duration": tl.duration,
        "chapters": [{"t": round(c.start, 2), "layout": c.layout, "note": c.note} for c in tl.layouts],
        "titles": [t.primary + (f" / {t.secondary}" if t.secondary else "") for t in tl.titles],
        "music": tl.music.file, "report": tl.report,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    return [srt, summary]
