"""Privacy QA: render every Nth second of a screen-recording asset with its planned blurs
applied (Gaussian, like the final render) into labelled contact sheets for review.

  yte blur-audit <project> [--asset ...] [--every 1] [--start 0 --end 9999]
Outputs work/blur_audit/sheet_XX.jpg. Frames where a blur is active get a magenta tag.
"""

from __future__ import annotations

import shutil
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from editor.media import media_info, run
from editor.project import Project, read_json

THUMB_W = 200
COLS = 10
ROWS = 4


def audit(proj: Project, asset: str | None = None, every: float = 1.0, start: float = 0.0,
          end: float = 1e9) -> list[Path]:
    plan = read_json(proj.dir / "edit_plan.json")
    blurs_by_asset = plan.get("blurs", {})
    asset = asset or next(iter(blurs_by_asset))
    blurs = blurs_by_asset.get(asset, [])
    limit = float(plan.get("asset_limit", {}).get(asset, 1e9))
    src = proj.dir / asset
    dur = min(media_info(src).duration, limit, end)
    out = proj.work / "blur_audit"
    frames = out / "frames"
    if out.exists():
        shutil.rmtree(out)
    frames.mkdir(parents=True)
    run(["ffmpeg", "-y", "-ss", f"{start}", "-to", f"{dur}", "-i", str(src),
         "-vf", f"fps=1/{every},scale={THUMB_W * 2}:-2", str(frames / "f_%05d.png")])
    files = sorted(frames.glob("f_*.png"))
    try:
        font = ImageFont.truetype("arialbd.ttf", 18)
    except OSError:
        font = ImageFont.load_default()
    thumbs = []
    for i, f in enumerate(files):
        t = start + i * every
        im = Image.open(f).convert("RGB")
        W, H = im.size
        active = [b for b in blurs if b.get("start", 0) <= t < b.get("end", 1e9)]
        for b in active:
            x, y, w, h = b["rect"]
            box = (int(x * W), int(y * H), int((x + w) * W), int((y + h) * H))
            region = im.crop(box).filter(ImageFilter.GaussianBlur(12))
            tint = Image.new("RGB", region.size, (225, 228, 232))
            im.paste(Image.blend(region, tint, 0.72), box[:2])
        im = im.resize((THUMB_W, int(H * THUMB_W / W)))
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, 64, 22], fill=(255, 61, 154) if active else (0, 0, 0))
        d.text((3, 2), f"{t:.0f}s", fill=(255, 255, 255), font=font)
        thumbs.append(im)
    sheets = []
    per = COLS * ROWS
    tw, th = thumbs[0].size
    for n in range(0, len(thumbs), per):
        batch = thumbs[n:n + per]
        rows = (len(batch) + COLS - 1) // COLS
        sheet = Image.new("RGB", (COLS * tw, rows * th), "black")
        for i, im in enumerate(batch):
            sheet.paste(im, ((i % COLS) * tw, (i // COLS) * th))
        p = out / f"sheet_{n // per + 1:02}.jpg"
        sheet.save(p, quality=82)
        sheets.append(p)
    shutil.rmtree(frames)
    return sheets
