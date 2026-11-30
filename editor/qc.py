"""Automatic quality checks on a delivered file. Each check -> PASS / WARN / FAIL.

Spec checks (codec, profile, colour tags, CFR, GOP), timing (duration vs timeline,
A/V sync), audio (loudness, true peak, unexpected silence), picture (black frames,
frozen frames), and Shorts constraints (vertical, <= 3 min).
"""

from __future__ import annotations

import json
import re
from fractions import Fraction
from pathlib import Path

from editor.media import ffprobe, run
from editor.timeline import Timeline


def _ffmpeg_log(path: Path, af: str | None = None, vf: str | None = None) -> str:
    cmd = ["ffmpeg", "-hide_banner", "-nostats", "-v", "info", "-i", str(path)]
    if vf:
        cmd += ["-vf", vf]
    else:
        cmd += ["-vn"]
    if af:
        cmd += ["-af", af]
    else:
        cmd += ["-an"]
    cmd += ["-f", "null", "-"]
    return run(cmd).stderr


def check(path: Path, tl: Timeline | None = None) -> dict:
    res: list[dict] = []

    def add(name: str, ok: bool | None, detail: str, warn: bool = False):
        status = "PASS" if ok else ("WARN" if warn or ok is None else "FAIL")
        res.append({"check": name, "status": status, "detail": detail})

    info = ffprobe(path)
    v = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    fmt = info["format"]
    dur = float(fmt["duration"])

    # ---- container / video spec
    add("video codec", v and v["codec_name"] == "h264" and v.get("profile") == "High",
        f"{v.get('codec_name')} {v.get('profile')} L{v.get('level')}")
    add("resolution", (v["width"], v["height"]) == ((tl.export.width, tl.export.height) if tl else (1080, 1920)),
        f"{v['width']}x{v['height']}")
    rfr, afr = Fraction(v["r_frame_rate"]), Fraction(v["avg_frame_rate"])
    add("constant frame rate", abs(float(rfr) - float(afr)) < 0.01 and (not tl or abs(float(rfr) - tl.export.fps) < 0.01),
        f"r={float(rfr):.3f} avg={float(afr):.3f}")
    add("pixel format", v["pix_fmt"] == "yuv420p", v["pix_fmt"])
    tags = (v.get("color_range"), v.get("color_space"), v.get("color_primaries"), v.get("color_transfer"))
    add("colour tags (tv/bt709)", tags == ("tv", "bt709", "bt709", "bt709"), "/".join(str(t) for t in tags))
    mb = Path(path).stat().st_size / 1e6
    vbr = int(v.get("bit_rate") or 0) / 1e6
    add("video bitrate", 8 <= vbr <= 60, f"{vbr:.1f} Mbps (YouTube 1080p30 SDR recommends ≥8), file {mb:.1f} MB", warn=True)
    with open(path, "rb") as fh:
        head = fh.read(64 * 1024)
    add("faststart (moov first)", head.find(b"moov") != -1 and (head.find(b"mdat") == -1 or head.find(b"moov") < head.find(b"mdat")),
        "moov atom before mdat")

    # GOP: keyframe spacing
    kf = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-skip_frame", "nokey", "-show_entries",
              "frame=pts_time", "-of", "csv=p=0", str(path)]).stdout.split()
    kts = [float(x) for x in kf if x.strip()]
    gaps = [b - a_ for a_, b in zip(kts, kts[1:])]
    add("keyframe interval ≤ 1 s", bool(gaps) and max(gaps) <= 1.01, f"max {max(gaps) if gaps else 0:.2f}s, {len(kts)} keyframes")

    # ---- timing
    if tl:
        add("duration matches timeline", abs(dur - tl.duration) <= 1.5 / tl.export.fps,
            f"file {dur:.3f}s vs timeline {tl.duration:.3f}s")
    if a:
        vd, ad = float(v.get("duration", dur)), float(a.get("duration", dur))
        add("A/V duration sync", abs(vd - ad) < 0.05, f"video {vd:.3f}s audio {ad:.3f}s (Δ {abs(vd - ad) * 1000:.0f} ms)")
        add("audio format", a["codec_name"] == "aac" and a["sample_rate"] == "48000" and a["channels"] == 2,
            f"{a['codec_name']} {a['sample_rate']} Hz {a['channels']}ch {int(a.get('bit_rate', 0)) // 1000} kbps")

        # ---- loudness
        log = _ffmpeg_log(path, af="ebur128=peak=true")
        i_m = re.findall(r"I:\s+(-?[\d.]+) LUFS", log)
        p_m = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", log)
        lufs = float(i_m[-1]) if i_m else None
        tp = float(p_m[-1]) if p_m else None
        target = tl.audio.target_lufs if tl else -14.0
        add("integrated loudness", lufs is not None and abs(lufs - target) <= 1.0, f"{lufs} LUFS (target {target} ±1)")
        add("true peak", tp is not None and tp <= -1.0, f"{tp} dBTP (≤ -1.0)")

        sil = _ffmpeg_log(path, af="silencedetect=n=-45dB:d=0.8")
        spans = re.findall(r"silence_duration: ([\d.]+)", sil)
        add("no dead air (>0.8 s below -45 dB)", not spans, f"{len(spans)} span(s) {spans}", warn=True)
    else:
        add("audio present", False, "no audio stream")

    # ---- picture
    blk = _ffmpeg_log(path, vf="blackdetect=d=0.15:pix_th=0.08")
    blacks = re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", blk)
    add("no black frames", not blacks, f"{blacks}" if blacks else "none")
    frz = _ffmpeg_log(path, vf="freezedetect=n=0.002:d=1.5")
    freezes = re.findall(r"freeze_start: ([\d.]+)", frz)
    add("no frozen picture > 1.5 s", not freezes, f"starts at {freezes}" if freezes else "none", warn=True)

    # ---- format constraints
    if tl is not None and getattr(tl, "format", "short") == "full":
        add("Full: 16:9 1920x1080", (v["width"], v["height"]) == (1920, 1080), f"{v['width']}x{v['height']}")
    else:
        add("Shorts: vertical", v["height"] > v["width"], f"{v['width']}x{v['height']}")
        add("Shorts: ≤ 3 min", dur <= 180, f"{dur:.1f}s")

    if tl:
        warns = tl.report.get("warnings", [])
        add("timeline build warnings", not warns, "; ".join(warns) or "none", warn=True)

    summary = {s: sum(1 for r in res if r["status"] == s) for s in ("PASS", "WARN", "FAIL")}
    return {"file": str(path), "summary": summary, "passed": summary["FAIL"] == 0, "checks": res}


def report_md(r: dict) -> str:
    icon = {"PASS": "✅", "WARN": "⚠️", "FAIL": "❌"}
    s = r["summary"]
    L = [f"# QC report: {Path(r['file']).name}", "",
         f"**{'PASSED' if r['passed'] else 'FAILED'}**: {s['PASS']} pass, {s['WARN']} warn, {s['FAIL']} fail", "",
         "| | Check | Detail |", "|---|---|---|"]
    L += [f"| {icon[c['status']]} | {c['check']} | {c['detail']} |" for c in r["checks"]]
    return "\n".join(L) + "\n"


def save(r: dict, out_md: Path) -> None:
    out_md.write_text(report_md(r), encoding="utf-8")
    out_md.with_suffix(".json").write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
