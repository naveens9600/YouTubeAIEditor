"""Ingest: register sources in a project and build analysis-friendly intermediates.

The original file is never modified. We create:
  work/proxy.mp4      small constant-frame-rate H.264 (fast to scrub/analyze)
  work/audio_48k.wav  full-quality PCM for mixing/cleanup
  work/audio_16k.wav  mono 16 kHz for speech recognition
  work/media.json     probed metadata
ffmpeg applies display rotation automatically, so all outputs are upright.
"""

from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path

from editor.media import console, media_info, run
from editor.project import AUDIO_EXT, IMAGE_EXT, VIDEO_EXT, Project, write_json

PROXY_HEIGHT = 960
PROXY_FPS = 30


def create_project(name: str, sources: list[Path], broll: list[Path]) -> Project:
    proj = Project(name).ensure()
    cfg = proj.load() if proj.exists() else {
        "name": name, "created": datetime.now().isoformat(timespec="seconds"),
        "language": "ta", "format": "short", "sources": [], "broll": [],
    }

    def _copy(src: Path, dest_dir: Path) -> str:
        dest = dest_dir / src.name
        if not dest.exists() or dest.stat().st_size != src.stat().st_size:
            shutil.copy2(src, dest)
        return str(dest.relative_to(proj.dir)).replace("\\", "/")

    for s in sources:
        if s.suffix.lower() not in VIDEO_EXT:
            raise ValueError(f"Not a video file: {s}")
        rel = _copy(s, proj.input)
        if rel not in cfg["sources"]:
            cfg["sources"].append(rel)
    for b in broll:
        if b.suffix.lower() not in IMAGE_EXT | VIDEO_EXT | AUDIO_EXT:
            raise ValueError(f"Unsupported B-roll file: {b}")
        rel = _copy(b, proj.input / "broll")
        if rel not in cfg["broll"]:
            cfg["broll"].append(rel)

    proj.save(cfg)
    return proj


def ingest(proj: Project, force: bool = False) -> dict:
    cfg = proj.load()
    if not cfg["sources"]:
        raise ValueError("Project has no sources")
    work = proj.work
    work.mkdir(parents=True, exist_ok=True)
    clips = None
    if len(cfg["sources"]) == 1:
        src_rel = cfg["sources"][0]
    else:
        # Several takes (e.g. Intro + Main): join them, in order, into one programme master.
        src_rel, clips = "work/program.mov", build_program(proj, cfg["sources"], force)
    src = proj.dir / src_rel
    info = media_info(src)

    proxy = work / "proxy.mp4"
    scale = f"{PROXY_HEIGHT}:-2" if info.width > info.height else f"-2:{PROXY_HEIGHT}"
    if force or not proxy.exists():
        console.print(f"[cyan]Building proxy[/] ({PROXY_HEIGHT}p @ {PROXY_FPS}fps)...")
        run([
            "ffmpeg", "-y", "-i", str(src),
            "-vf", f"scale={scale}:flags=bicubic,fps={PROXY_FPS},format=yuv420p",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "26", "-g", str(PROXY_FPS),
            "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(proxy),
        ])

    a48, a16 = work / "audio_48k.wav", work / "audio_16k.wav"
    if info.has_audio and (force or not a48.exists()):
        console.print("[cyan]Extracting audio[/]...")
        run(["ffmpeg", "-y", "-i", str(src), "-vn", "-ac", "2", "-ar", "48000", "-c:a", "pcm_s24le", str(a48)])
        run(["ffmpeg", "-y", "-i", str(src), "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(a16)])

    meta = {"source": src_rel, **info.to_dict(),
            "proxy": {"path": "work/proxy.mp4", "height": PROXY_HEIGHT, "fps": PROXY_FPS}}
    if clips:
        meta["clips"] = clips
    write_json(work / "media.json", meta)
    return meta


def build_program(proj: Project, sources: list[str], force: bool = False) -> list[dict]:
    """Concatenate takes into work/program.mp4: upright, CFR 30, limited-range BT.709, 48 kHz stereo.

    Returns [{source, start, end}] so edits can refer back to the original takes."""
    out = proj.work / "program.mov"
    infos = [media_info(proj.dir / s) for s in sources]
    clips, t = [], 0.0
    for s, i in zip(sources, infos):
        clips.append({"source": s, "start": round(t, 3), "end": round(t + i.duration, 3)})
        t += i.duration
    if out.exists() and not force:
        return clips
    w, h = infos[0].width, infos[0].height
    inputs, f = [], []
    for k, s in enumerate(sources):
        inputs += ["-i", str(proj.dir / s)]
        f.append(f"[{k}:v]fps={PROXY_FPS},scale={w}:{h}:flags=lanczos:in_range=auto:out_range=tv,"
                 f"format=yuv420p,setsar=1[v{k}]")
        f.append(f"[{k}:a]aresample=48000,aformat=sample_rates=48000:channel_layouts=stereo[a{k}]")
    f.append("".join(f"[v{k}][a{k}]" for k in range(len(sources))) + f"concat=n={len(sources)}:v=1:a=1[v][a]")
    console.print(f"[cyan]Joining {len(sources)} takes[/] into work/program.mov ({t:.1f}s)...")
    run(["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(f), "-map", "[v]", "-map", "[a]",
         "-c:v", "libx264", "-preset", "fast", "-crf", "14", "-g", "15", "-pix_fmt", "yuv420p",
         "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
         "-c:a", "pcm_s24le", str(out)])   # .mov keeps the audio uncompressed
    return clips
