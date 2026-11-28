"""Data-driven video polish for camera footage (screenshots/graphics are untouched).

Decides gentle corrections from the visual analysis (work/analysis/visual.json):
  exposure (gamma), contrast, vibrance (skin-safe saturation), warmth,
  clarity (unsharp on luma) and denoise (only for dim/noisy footage).
Every value is clamped to a "do no harm" range: phone footage is usually already
processed, so the goal is consistency and punch, not a heavy look.
"""

from __future__ import annotations

from pydantic import BaseModel


class Grade(BaseModel):
    enabled: bool = True
    gamma: float = 1.0          # >1 brightens mid-tones
    contrast: float = 1.0
    saturation: float = 1.0
    vibrance: float = 0.0       # boosts muted colours more than already-saturated ones (skin-safe)
    warmth: float = 0.0         # +: warmer (adds red/removes blue in mids), -: cooler
    sharpen: float = 0.0        # unsharp luma amount
    denoise: float = 0.0        # hqdn3d luma spatial strength (0 = off)
    reasons: list[str] = []


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def auto_grade(vsum: dict, targets: dict | None = None) -> Grade:
    t = {"brightness": 0.50, "contrast": 0.28, "saturation": 0.28, **(targets or {})}
    g, why = Grade(), []

    b = vsum["brightness"]
    if abs(b - t["brightness"]) > 0.03:
        g.gamma = round(_clamp(1 + (t["brightness"] - b) * 1.6, 0.85, 1.25), 3)
        why.append(f"brightness {b:.2f} -> gamma {g.gamma}")

    c = vsum["contrast"]
    g.contrast = round(_clamp(t["contrast"] / max(c, 1e-3), 1.0, 1.12), 3)
    if g.contrast > 1.0:
        why.append(f"contrast {c:.2f} -> x{g.contrast}")

    s = vsum["saturation"]
    if s < t["saturation"]:
        deficit = (t["saturation"] - s) / t["saturation"]
        g.vibrance = round(_clamp(deficit * 0.8, 0.0, 0.35), 3)
        g.saturation = round(_clamp(1 + deficit * 0.3, 1.0, 1.1), 3)
        why.append(f"saturation {s:.2f} (muted) -> vibrance {g.vibrance}, sat x{g.saturation}")

    if "clipped_highlights" in vsum["flags"]:
        g.contrast = min(g.contrast, 1.0)
        g.gamma = min(g.gamma, 1.0)
        why.append("highlights clipping -> no extra contrast/brightening")

    sharp = vsum["sharpness"]
    g.sharpen = round(_clamp((900 - sharp) / 900 * 0.8, 0.2, 0.8), 2)
    why.append(f"sharpness {sharp:.0f} -> clarity {g.sharpen} (survives YouTube compression)")

    if b < 0.35 or "underexposed" in vsum["flags"]:
        g.denoise = 2.5
        why.append("dim footage -> light denoise")

    g.warmth = 0.03  # tiny warm bias flatters skin under overcast/daylight
    g.reasons = why
    return g


def _measure(frames: list, chain: str, tmp) -> tuple[float, float]:
    """Mean luma and HSV saturation of frames after applying `chain`."""
    import numpy as np
    from PIL import Image

    from editor.media import run

    lum, sat = [], []
    for i, fr in enumerate(frames):
        out = tmp / f"cal_{i}.png"
        vf = "format=yuv420p" + ("," + chain if chain else "")
        run(["ffmpeg", "-y", "-i", str(fr), "-vf", vf, "-frames:v", "1", str(out)])
        im = Image.open(out).convert("RGB")
        lum.append(np.asarray(im.convert("L"), dtype=float).mean() / 255)
        sat.append(np.asarray(im.convert("HSV"), dtype=float)[..., 1].mean() / 255)
    return float(np.mean(lum)), float(np.mean(sat))


def calibrate(g: Grade, frames: list, tmp, target_sat: float = 0.27, iters: int = 5) -> Grade:
    """Measure the real effect of the chain on sample frames and correct vibrance/gamma.

    Keeps overall brightness where it was (or at the gamma-corrected target) and lands
    saturation within ~0.01 of target, so results don't depend on filter quirks."""
    tmp.mkdir(parents=True, exist_ok=True)
    base_l, base_s = _measure(frames, "", tmp)
    want_l = base_l if g.gamma == 1.0 else min(0.55, max(0.42, base_l * g.gamma ** 0.6))
    want_s = max(base_s, target_sat)
    log = [f"calibration: before luma {base_l:.3f} sat {base_s:.3f}; target luma {want_l:.3f} sat {want_s:.3f}"]
    for _ in range(iters):
        lum, sat = _measure(frames, filter_chain(g), tmp)
        log.append(f"  vib {g.vibrance:.3f} sat x{g.saturation} gamma {g.gamma:.3f} -> luma {lum:.3f} sat {sat:.3f}")
        ok_s, ok_l = abs(sat - want_s) < 0.01, abs(lum - want_l) < 0.006
        if ok_s and ok_l:
            break
        if not ok_s:
            # Scale the colour boost proportionally to the remaining error.
            gain = (want_s - base_s) / max(sat - base_s, 1e-3)
            g.vibrance = round(_clamp(g.vibrance * gain, 0.0, 0.35), 3)
            g.saturation = round(_clamp(1 + (g.saturation - 1) * gain, 1.0, 1.1), 3)
        if not ok_l:
            g.gamma = round(_clamp(g.gamma * (want_l / max(lum, 1e-3)) ** 1.8, 0.85, 1.25), 3)
    g.reasons = g.reasons + log
    return g


def filter_chain(g: Grade) -> str:
    """FFmpeg filters, applied in limited-range yuv after scaling."""
    if not g.enabled:
        return ""
    f = []
    if g.denoise > 0:
        f.append(f"hqdn3d={g.denoise}:{g.denoise * 0.6:.2f}:{g.denoise * 1.5:.2f}:{g.denoise:.2f}")
    if (g.gamma, g.contrast, g.saturation) != (1.0, 1.0, 1.0):
        f.append(f"eq=gamma={g.gamma}:contrast={g.contrast}:saturation={g.saturation}")
    if g.vibrance > 0:
        f.append(f"vibrance=intensity={g.vibrance}")
    if g.warmth:
        w = g.warmth
        f.append(f"colorbalance=rm={w:.3f}:bm={-w:.3f}:rh={w / 2:.3f}:bh={-w / 2:.3f}")
    if g.sharpen > 0:
        f.append(f"unsharp=5:5:{g.sharpen}:5:5:0")
    return ",".join(f)
