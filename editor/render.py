"""Final render: FFmpeg prepares a constant-frame-rate cut, Remotion draws the
graphics on top, FFmpeg muxes the audio.

  work/cut.mp4        timeline segments joined, CFR, rotation baked, short GOP
  work/voice_cut.wav  matching voice track (10 ms fades at every join)
  work/remotion_props.json
  output/<name>_vN.mp4
"""

from __future__ import annotations

import shutil
import subprocess
import time
from pathlib import Path

from editor.media import av_offset, console, run
from editor.project import ROOT, Project, read_json, write_json
from editor.timeline import Timeline

REMOTION = ROOT / "remotion"


def _concat_filter(tl: Timeline, video: bool, audio: bool, grade: bool = True,
                   av_offset: float = 0.0) -> str:
    """Per-segment trim + concat. Audio is cut sample-exact. Video is cut FRAME-exact on the output
    grid (frames round(out_start*fps) .. round(out_end*fps)), so rounding never accumulates across
    many cuts (it used to drift ~0.5 s over 70 cuts). `av_offset` = audio start - video start of the
    source: src times are in the audio clock, so the picture is read at src + av_offset."""
    from editor.grade import Grade, filter_chain

    f, labels = [], []
    fps = tl.canvas.fps
    gf = filter_chain(Grade(**tl.grade)) if (grade and tl.grade) else ""
    for i, s in enumerate(tl.segments):
        sp = s.speed or 1.0
        d = (s.src_end - s.src_start) / sp
        pts = "PTS-STARTPTS" if sp == 1.0 else f"(PTS-STARTPTS)/{sp}"
        if video:
            f0, f1 = round(s.out_start * fps), round(s.out_end * fps)
            nf = f1 - f0
            if nf > 0:
                # source time shown at output frame f0 (sub-frame correction), in the video clock
                vs = s.src_start + (f0 / fps - s.out_start) * sp + av_offset
                ve = vs + (nf + 2) * sp / fps
                # Phone footage is often full-range (yuvj420p): convert explicitly to limited-range BT.709.
                f.append(f"[0:v]trim=start={max(0.0, vs):.6f}:end={ve:.6f},setpts={pts},fps={fps},"
                         f"tpad=stop_mode=clone:stop=3,trim=end_frame={nf},setpts=PTS-STARTPTS,"
                         f"scale={tl.canvas.width}:{tl.canvas.height}:flags=lanczos:in_range=auto:out_range=tv,"
                         f"format=yuv420p{',' + gf if gf else ''},setsar=1[v{i}]")
                labels.append(f"[v{i}]")
        if audio:
            tempo = f",atempo={sp}" if sp != 1.0 else ""
            mute = ",volume=0" if s.mute else ""
            f.append(f"[0:a]atrim={s.src_start}:{s.src_end},asetpts=PTS-STARTPTS{tempo}{mute},"
                     f"afade=t=in:d=0.01,afade=t=out:st={max(0, d - 0.01):.3f}:d=0.01[a{i}]")
    if video and audio:
        raise ValueError("build video and audio graphs separately (video drops zero-frame segments)")
    ins = "".join(labels) if video else "".join(f"[a{i}]" for i in range(len(tl.segments)))
    n = ins.count("[")
    f.append(f"{ins}concat=n={n}:v={int(video)}:a={int(audio)}" + ("[vout]" if video else "[aout]"))
    return ";".join(f)


def prepare_cut(proj: Project, tl: Timeline, force: bool = False) -> tuple[Path, Path]:
    cut, voice = proj.work / "cut.mp4", proj.work / "voice_cut.wav"
    stamp = proj.work / "cut.stamp.json"
    src = proj.dir / tl.source.path
    off = av_offset(src)
    key = {"segments": [s.model_dump() for s in tl.segments], "canvas": tl.canvas.model_dump(), "grade": tl.grade,
           "cut_algo": 2, "av_offset": off}
    if not force and cut.exists() and voice.exists() and stamp.exists() and read_json(stamp) == key:
        return cut, voice
    console.print(f"[cyan]Preparing CFR cut video[/] (high quality mezzanine, A/V offset {off:+.3f}s)...")
    run(["ffmpeg", "-y", "-i", str(src), "-filter_complex", _concat_filter(tl, True, False, av_offset=off),
         "-map", "[vout]", "-c:v", "libx264", "-preset", "medium", "-crf", "14", "-g", "15",
         "-pix_fmt", "yuv420p", "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709",
         "-color_trc", "bt709", "-an", str(cut)])
    run(["ffmpeg", "-y", "-i", str(proj.work / "audio_48k.wav"), "-filter_complex",
         _concat_filter(tl, False, True), "-map", "[aout]", "-c:a", "pcm_s24le", str(voice)])
    write_json(stamp, key)
    return cut, voice


def _next_version(out_dir: Path, name: str) -> Path:
    n = 1
    while (out_dir / f"{name}_v{n}.mp4").exists():
        n += 1
    return out_dir / f"{name}_v{n}.mp4"


def remotion_render(proj: Project, props: Path, out: Path, *, frames: str | None = None,
                    scale: float = 1.0, still_frame: int | None = None) -> None:
    npx = shutil.which("npx") or "npx"
    args = [npx, "remotion", "still" if still_frame is not None else "render", "src/index.ts", "Short", str(out),
            f"--props={props}", f"--public-dir={proj.dir}", f"--scale={scale}", "--log=error",
            "--timeout=120000"]   # long videos on a busy 2-core CPU need more than the 30 s default
    if still_frame is not None:
        args.append(f"--frame={still_frame}")
    else:
        # Near-lossless intermediate in BT.709; the single delivery encode happens in editor/export.py.
        args += ["--muted", "--codec=h264", "--crf=10", "--x264-preset=fast", "--pixel-format=yuv420p",
                 "--color-space=bt709"]
        if frames:
            args.append(f"--frames={frames}")
    console.print(f"[cyan]Remotion {'still' if still_frame is not None else 'render'}[/] → {out.name}")
    t0 = time.time()
    proc = subprocess.run(args, cwd=REMOTION, text=True, encoding="utf-8", errors="replace",
                          capture_output=True, shell=False)
    if proc.returncode != 0:
        raise RuntimeError(f"Remotion failed:\n{proc.stdout[-3000:]}\n{proc.stderr[-3000:]}")
    console.print(f"  done in {time.time() - t0:.0f}s")


def write_props(proj: Project, tl: Timeline) -> Path:
    props = tl.model_dump(mode="json")
    props["video"] = "work/cut.mp4"
    path = proj.work / "remotion_props.json"
    write_json(path, props)
    return path


def render(proj: Project, *, scale: float = 1.0, frames: str | None = None,
           reuse_graphics: bool = True) -> Path:
    tl = Timeline.model_validate(read_json(proj.dir / "timeline.json"))
    cut, voice = prepare_cut(proj, tl)
    props = write_props(proj, tl)
    gfx = proj.work / "graphics.mp4"
    gstamp = proj.work / "graphics.stamp.json"
    gkey = {"props": read_json(props), "scale": scale, "frames": frames, "enc": "crf10-bt709"}
    # Graphics only depend on the visual timeline; audio-only changes skip the Remotion pass.
    vis = {k: v for k, v in gkey["props"].items() if k not in ("sfx", "music", "audio", "report")}
    gkey["props"] = vis
    # The graphics embed work/cut.mp4, so a rebuilt cut (e.g. new cut algorithm / A/V offset) must re-render.
    cstamp = proj.work / "cut.stamp.json"
    gkey["cut"] = read_json(cstamp) if cstamp.exists() else None
    if reuse_graphics and gfx.exists() and gstamp.exists() and read_json(gstamp) == gkey:
        console.print("[dim]Graphics unchanged - reusing work/graphics.mp4[/]")
    else:
        remotion_render(proj, props, gfx, frames=frames, scale=scale)
        write_json(gstamp, gkey)

    from editor.audio_mix import mix
    mixed, rep = mix(proj, tl, voice)
    console.print(f"  mix: {rep['loudness']['integrated_lufs']} LUFS, TP {rep['loudness']['true_peak_dbtp']} dBTP, "
                  f"music: {rep['music'] or 'none'}, SFX placed {len(rep['sfx_placed'])}, missing {len(rep['sfx_missing'])}")

    from editor import qc
    from editor.export import deliver, write_sidecars

    out = _next_version(proj.output, proj.name)
    deliver(gfx, mixed, tl, out)
    side = write_sidecars(tl, out)
    console.print(f"  sidecars: {', '.join(p.name for p in side)}")

    console.print("[cyan]Quality checks[/]...")
    r = qc.check(out, tl)
    qc.save(r, out.with_suffix(".qc.md"))
    for c in r["checks"]:
        if c["status"] != "PASS":
            console.print(f"  [{'red' if c['status'] == 'FAIL' else 'yellow'}]{c['status']}[/] {c['check']}: {c['detail']}")
    s = r["summary"]
    console.print(f"  QC: [{'green' if r['passed'] else 'red'}]{'PASSED' if r['passed'] else 'FAILED'}[/] "
                  f"({s['PASS']} pass, {s['WARN']} warn, {s['FAIL']} fail) → {out.with_suffix('.qc.md').name}")
    return out


def stills(proj: Project, times: list[float], scale: float = 0.5) -> list[Path]:
    tl = Timeline.model_validate(read_json(proj.dir / "timeline.json"))
    prepare_cut(proj, tl)
    props = write_props(proj, tl)
    outs = []
    sdir = proj.work / "stills"
    sdir.mkdir(exist_ok=True)
    for t in times:
        f = min(int(round(t * tl.canvas.fps)), int(tl.duration * tl.canvas.fps) - 1)
        out = sdir / f"still_{t:05.2f}.png"
        remotion_render(proj, props, out, still_frame=f, scale=scale)
        outs.append(out)
    return outs
