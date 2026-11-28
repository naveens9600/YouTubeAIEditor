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
    # Phase 1 handles a single primary source; multi-clip comes with the timeline.
    src = proj.dir / cfg["sources"][0]
    info = media_info(src)
    work = proj.work

    proxy = work / "proxy.mp4"
    if force or not proxy.exists():
        console.print(f"[cyan]Building proxy[/] ({PROXY_HEIGHT}p @ {PROXY_FPS}fps)...")
        run([
            "ffmpeg", "-y", "-i", str(src),
            "-vf", f"scale=-2:{PROXY_HEIGHT}:flags=bicubic,fps={PROXY_FPS},format=yuv420p",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "26", "-g", str(PROXY_FPS),
            "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(proxy),
        ])

    a48, a16 = work / "audio_48k.wav", work / "audio_16k.wav"
    if info.has_audio and (force or not a48.exists()):
        console.print("[cyan]Extracting audio[/]...")
        run(["ffmpeg", "-y", "-i", str(src), "-vn", "-ac", "2", "-ar", "48000", "-c:a", "pcm_s24le", str(a48)])
        run(["ffmpeg", "-y", "-i", str(src), "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(a16)])

    meta = {"source": cfg["sources"][0], **info.to_dict(),
            "proxy": {"path": "work/proxy.mp4", "height": PROXY_HEIGHT, "fps": PROXY_FPS}}
    write_json(work / "media.json", meta)
    return meta
