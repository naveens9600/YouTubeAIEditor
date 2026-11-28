"""Timestamped contact sheets so a human (or Claude) can see the footage at a glance."""

from __future__ import annotations

import shutil
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from editor.media import run

THUMB_W = 270
COLS, ROWS = 6, 3


def _font(size: int):
    for name in ("arialbd.ttf", "arial.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def contact_sheets(video: Path, out_dir: Path, every: float = 1.0) -> list[str]:
    frames_dir = out_dir / "frames"
    if frames_dir.exists():
        shutil.rmtree(frames_dir)
    frames_dir.mkdir(parents=True)
    run(["ffmpeg", "-y", "-i", str(video), "-vf", f"fps=1/{every},scale={THUMB_W}:-2",
         "-q:v", "4", str(frames_dir / "f_%04d.jpg")])

    files = sorted(frames_dir.glob("f_*.jpg"))
    if not files:
        return []
    font = _font(18)
    tw, th = Image.open(files[0]).size
    per = COLS * ROWS
    sheets = []
    for n in range(0, len(files), per):
        batch = files[n:n + per]
        rows = (len(batch) + COLS - 1) // COLS
        sheet = Image.new("RGB", (COLS * tw, rows * th), "black")
        draw = ImageDraw.Draw(sheet)
        for i, f in enumerate(batch):
            x, y = (i % COLS) * tw, (i // COLS) * th
            sheet.paste(Image.open(f), (x, y))
            t = (n + i) * every + every / 2  # fps filter samples mid-interval
            label = f"{int(t // 60)}:{t % 60:04.1f}"
            draw.rectangle([x, y, x + 78, y + 24], fill=(0, 0, 0))
            draw.text((x + 4, y + 2), label, fill=(255, 220, 0), font=font)
        path = out_dir / f"sheet_{n // per + 1:02}.jpg"
        sheet.save(path, quality=85)
        sheets.append(path.name)
    return sheets
