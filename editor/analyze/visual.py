"""Visual analysis: shot changes, face track, exposure/sharpness/color stats."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

SAMPLE_FPS = 5


def scenes(video: Path, threshold: float = 27.0) -> list[dict]:
    from scenedetect import ContentDetector, detect

    result = detect(str(video), ContentDetector(threshold=threshold), show_progress=False)
    return [{"start": round(a.get_seconds(), 3), "end": round(b.get_seconds(), 3)} for a, b in result]


def _largest_face(gray: np.ndarray, cascade) -> tuple[int, int, int, int] | None:
    h = gray.shape[0]
    faces = cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5,
                                     minSize=(int(h * 0.06), int(h * 0.06)))
    if len(faces) == 0:
        return None
    return tuple(int(v) for v in max(faces, key=lambda f: f[2] * f[3]))


def frame_stats(video: Path) -> dict:
    """Sample frames at SAMPLE_FPS; track the largest face and image quality metrics."""
    cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    cap = cv2.VideoCapture(str(video))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    step = max(1, round(fps / SAMPLE_FPS))
    samples, idx = [], 0
    prev_small = None
    while True:
        ok = cap.grab()
        if not ok:
            break
        if idx % step == 0:
            ok, frame = cap.retrieve()
            if not ok:
                break
            H, W = frame.shape[:2]
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
            small = cv2.resize(gray, (64, 112))
            motion = float(np.abs(small.astype(np.int16) - prev_small).mean()) if prev_small is not None else 0.0
            prev_small = small.astype(np.int16)
            face = _largest_face(gray, cascade)
            s = {
                "t": round(idx / fps, 3),
                "brightness": round(float(gray.mean()) / 255, 3),
                "contrast": round(float(gray.std()) / 255, 3),
                "saturation": round(float(hsv[..., 1].mean()) / 255, 3),
                "sharpness": round(float(cv2.Laplacian(gray, cv2.CV_64F).var()), 1),
                "clipped_highlights": round(float((gray >= 250).mean()), 4),
                "crushed_shadows": round(float((gray <= 5).mean()), 4),
                "motion": round(motion, 2),
            }
            if face:
                x, y, w, h = face
                s["face"] = {"cx": round((x + w / 2) / W, 4), "cy": round((y + h / 2) / H, 4),
                             "w": round(w / W, 4), "h": round(h / H, 4)}
            samples.append(s)
        idx += 1
    cap.release()
    return {"sample_fps": SAMPLE_FPS, "samples": samples, "summary": _summarize(samples)}


def _summarize(samples: list[dict]) -> dict:
    if not samples:
        return {}
    def med(k):
        return round(float(np.median([s[k] for s in samples])), 3)
    faces = [s["face"] for s in samples if "face" in s]
    out = {k: med(k) for k in ("brightness", "contrast", "saturation", "sharpness",
                               "clipped_highlights", "crushed_shadows", "motion")}
    out["face_detect_rate"] = round(len(faces) / len(samples), 3)
    if faces:
        for k in ("cx", "cy", "w", "h"):
            vals = [f[k] for f in faces]
            out[f"face_{k}_median"] = round(float(np.median(vals)), 4)
            out[f"face_{k}_std"] = round(float(np.std(vals)), 4)
    # Heuristic flags to drive the enhancement stage.
    flags = []
    if out["brightness"] < 0.35: flags.append("underexposed")
    if out["brightness"] > 0.7: flags.append("overexposed")
    if out["clipped_highlights"] > 0.03: flags.append("clipped_highlights")
    if out["contrast"] < 0.16: flags.append("flat_contrast")
    if out["saturation"] < 0.2: flags.append("low_saturation")
    if out["sharpness"] < 60: flags.append("soft_focus")
    out["flags"] = flags
    return out
