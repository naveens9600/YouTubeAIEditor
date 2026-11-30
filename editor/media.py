"""Thin, logged wrappers around ffmpeg/ffprobe."""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass, asdict
from fractions import Fraction
from pathlib import Path

from rich.console import Console

console = Console()


class FFmpegError(RuntimeError):
    pass


def run(cmd: list[str], *, quiet: bool = True, cwd: Path | None = None) -> subprocess.CompletedProcess:
    """Run a command, raising FFmpegError with stderr tail on failure."""
    if quiet and cmd and cmd[0] == "ffmpeg" and "-v" not in cmd:
        cmd = [cmd[0], "-hide_banner", "-nostats", "-loglevel", "error", *cmd[1:]]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          cwd=str(cwd) if cwd else None)
    if proc.returncode != 0:
        tail = "\n".join(proc.stderr.strip().splitlines()[-15:])
        raise FFmpegError(f"Command failed ({proc.returncode}): {' '.join(cmd[:6])} ...\n{tail}")
    return proc


def ffprobe(path: Path) -> dict:
    proc = run([
        "ffprobe", "-v", "error", "-print_format", "json",
        "-show_format", "-show_streams", str(path),
    ])
    return json.loads(proc.stdout)


def av_offset(path: Path) -> float:
    """Audio start minus video start (seconds) in a file.

    Audio extracted with `-vn` (work/audio_48k.wav) starts at the first audio sample, so all
    speech-derived times (transcript, cuts, timeline src_*) are in that audio clock. To read
    the matching picture, seek the video at src_time + av_offset."""
    data = ffprobe(path)
    st = {s["codec_type"]: float(s.get("start_time") or 0) for s in data["streams"]
          if s["codec_type"] in ("audio", "video")}
    return round(st.get("audio", 0.0) - st.get("video", 0.0), 6) if len(st) == 2 else 0.0


@dataclass
class MediaInfo:
    path: str
    duration: float
    width: int            # display width (after rotation)
    height: int           # display height (after rotation)
    coded_width: int
    coded_height: int
    rotation: int
    fps: float            # nominal frame rate
    avg_fps: float
    vfr: bool
    vcodec: str
    pix_fmt: str
    color_transfer: str | None
    video_bitrate: int | None
    has_audio: bool
    acodec: str | None
    sample_rate: int | None
    channels: int | None

    @property
    def orientation(self) -> str:
        if self.height > self.width:
            return "vertical"
        return "horizontal" if self.width > self.height else "square"

    def to_dict(self) -> dict:
        d = asdict(self)
        d["orientation"] = self.orientation
        return d


def _frac(s: str | None) -> float:
    try:
        f = Fraction(s or "0/1")
        return float(f) if f.denominator else 0.0
    except (ValueError, ZeroDivisionError):
        return 0.0


def media_info(path: Path) -> MediaInfo:
    data = ffprobe(path)
    v = next((s for s in data["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in data["streams"] if s["codec_type"] == "audio"), None)
    if v is None:
        raise ValueError(f"No video stream in {path}")

    rotation = 0
    for sd in v.get("side_data_list", []) or []:
        if "rotation" in sd:
            rotation = int(sd["rotation"])
    if not rotation and "rotate" in v.get("tags", {}):
        rotation = -int(v["tags"]["rotate"])

    w, h = int(v["width"]), int(v["height"])
    dw, dh = (h, w) if abs(rotation) % 180 == 90 else (w, h)
    fps, avg = _frac(v.get("r_frame_rate")), _frac(v.get("avg_frame_rate"))

    return MediaInfo(
        path=str(path),
        duration=float(data["format"].get("duration") or v.get("duration") or 0),
        width=dw, height=dh, coded_width=w, coded_height=h, rotation=rotation,
        fps=round(fps, 3), avg_fps=round(avg, 3),
        vfr=bool(fps and avg and abs(fps - avg) / fps > 0.01),
        vcodec=v.get("codec_name", ""), pix_fmt=v.get("pix_fmt", ""),
        color_transfer=v.get("color_transfer"),
        video_bitrate=int(v["bit_rate"]) if v.get("bit_rate") else None,
        has_audio=a is not None,
        acodec=a.get("codec_name") if a else None,
        sample_rate=int(a["sample_rate"]) if a else None,
        channels=int(a["channels"]) if a else None,
    )
