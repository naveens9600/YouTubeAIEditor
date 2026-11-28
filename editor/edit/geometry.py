"""Layout geometry: where the face video, proof image and bubble go on the canvas.

Kept in Python so validation (caption/face/highlight overlap) and the Remotion
renderer agree exactly. All rects normalized (x, y, w, h).
"""

from __future__ import annotations

Rect = tuple[float, float, float, float]

SPLIT_Y = 0.55          # top proof region height (fraction of canvas)
BUBBLE = (0.06, 0.60, 0.34, 0.34 * 9 / 16)  # x, y, w, h(canvas-normalized; h corrected for aspect)


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def face_crop_for_region(face: dict, src_w: int, src_h: int, region_w_px: float, region_h_px: float,
                         *, face_frac: float = 0.42, face_y: float = 0.38) -> Rect:
    """Source crop (normalized) that fills a region with the face at `face_y` of the
    region height and occupying ~`face_frac` of region height."""
    aspect = region_w_px / region_h_px
    face_h_px = face["h"] * src_h
    crop_h = _clamp(face_h_px / face_frac, 0.2 * src_h, src_h)
    crop_w = crop_h * aspect
    if crop_w > src_w:
        crop_w, crop_h = src_w, src_w / aspect
    cx, cy = face["cx"] * src_w, face["cy"] * src_h
    x = _clamp(cx - crop_w / 2, 0, src_w - crop_w)
    y = _clamp(cy - face_y * crop_h, 0, src_h - crop_h)
    return (round(x / src_w, 4), round(y / src_h, 4), round(crop_w / src_w, 4), round(crop_h / src_h, 4))


def split_face_crop(face: dict, src_w: int, src_h: int, cw: int, ch: int) -> Rect:
    return face_crop_for_region(face, src_w, src_h, cw, ch * (1 - SPLIT_Y), face_frac=0.36, face_y=0.40)


def bubble_rect(cw: int, ch: int, layout: str = "proof_with_bubble") -> Rect:
    """Square-in-pixels bubble. Cards put the face top-centre above the title (Ref 2)."""
    x, y, w, _ = BUBBLE
    if layout == "graphic_card":
        x, y, w = 0.31, 0.09, 0.38
    return (x, y, w, round(w * cw / ch, 4))


def bubble_face_crop(face: dict, src_w: int, src_h: int) -> Rect:
    return face_crop_for_region(face, src_w, src_h, 1, 1, face_frac=0.5, face_y=0.45)


def cover_placement(asset_w: int, asset_h: int, region: Rect, cw: int, ch: int,
                    focus: tuple[float, float]) -> Rect:
    """Canvas rect of an asset 'cover'-fitted into region, keeping `focus` visible."""
    rx, ry, rw, rh = region[0] * cw, region[1] * ch, region[2] * cw, region[3] * ch
    s = max(rw / asset_w, rh / asset_h)
    w, h = asset_w * s, asset_h * s
    x = _clamp(rx + rw / 2 - focus[0] * w, rx + rw - w, rx)
    y = _clamp(ry + rh / 2 - focus[1] * h, ry + rh - h, ry)
    return (x / cw, y / ch, w / cw, h / ch)


def contain_placement(asset_w: int, asset_h: int, region: Rect, cw: int, ch: int) -> Rect:
    rx, ry, rw, rh = region[0] * cw, region[1] * ch, region[2] * cw, region[3] * ch
    s = min(rw / asset_w, rh / asset_h)
    w, h = asset_w * s, asset_h * s
    return ((rx + (rw - w) / 2) / cw, (ry + (rh - h) / 2) / ch, w / cw, h / ch)


def asset_region(layout: str) -> Rect:
    return {
        "fullscreen_proof": (0, 0, 1, 1),
        "split_proof": (0, 0, 1, SPLIT_Y),
        "proof_with_bubble": (0.05, 0.05, 0.90, 0.59),
        "graphic_card": (0.1, 0.30, 0.8, 0.35),
    }.get(layout, (0, 0, 1, 1))


def to_canvas(rect_in_asset: Rect, placement: Rect) -> Rect:
    px, py, pw, ph = placement
    x, y, w, h = rect_in_asset
    return (px + x * pw, py + y * ph, w * pw, h * ph)


def overlaps(a: Rect, b: Rect) -> bool:
    return not (a[0] + a[2] <= b[0] or b[0] + b[2] <= a[0] or a[1] + a[3] <= b[1] or b[1] + b[3] <= a[1])
