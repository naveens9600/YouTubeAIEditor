"""Reference-video style analysis.

Downloads a YouTube video (for private style study only) and measures its editing
language: shot lengths / cut rate, face placement per shot, where on-screen text
lives, colour palette, loudness and audio "hit" density (SFX / beat cues).

Outputs to cache/references/<id>/:
  video.mp4, proxy.mp4, profile.json, shots.jpg, sheet_XX.jpg (2 fps)
Never reuse reference footage/audio in renders - profiles only.
"""

from __future__ import annotations

import re
from pathlib import Path

import cv2
import numpy as np

from editor.analyze import audio as audio_mod
from editor.analyze import frames as frames_mod
from editor.analyze import visual as visual_mod
from editor.media import console, media_info, run
from editor.project import CACHE, write_json

REF_DIR = CACHE / "references"


def video_id(url: str) -> str:
    m = re.search(r"(?:shorts/|v=|youtu\.be/)([\w-]{11})", url)
    return m.group(1) if m else re.sub(r"\W+", "_", url)[-24:]


def download(url: str) -> tuple[Path, dict]:
    import yt_dlp

    vid = video_id(url)
    out = REF_DIR / vid
    out.mkdir(parents=True, exist_ok=True)
    target = out / "video.mp4"
    meta_path = out / "source.json"
    if target.exists() and meta_path.exists():
        import json
        return target, json.loads(meta_path.read_text(encoding="utf-8"))

    opts = {
        "format": "bv*[height<=1920][width<=1920][ext=mp4]+ba[ext=m4a]/b[ext=mp4]/b",
        "merge_output_format": "mp4",
        "outtmpl": str(out / "video.%(ext)s"),
        "quiet": True, "no_warnings": True, "noplaylist": True,
        "js_runtimes": {"node": {}},
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
    meta = {k: info.get(k) for k in ("id", "title", "channel", "duration", "upload_date",
                                       "view_count", "like_count", "webpage_url")}
    write_json(meta_path, meta)
    return target, meta


def _shot_faces(video: Path, shots: list[tuple[float, float]]) -> list[dict]:
    """For each shot, sample its midpoint: face position/size and a layout guess."""
    cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    cap = cv2.VideoCapture(str(video))
    out = []
    for s, e in shots:
        cap.set(cv2.CAP_PROP_POS_MSEC, (s + e) / 2 * 1000)
        ok, frame = cap.read()
        info = {"start": round(s, 2), "end": round(e, 2), "dur": round(e - s, 2)}
        if ok:
            H, W = frame.shape[:2]
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = cascade.detectMultiScale(gray, 1.1, 5, minSize=(int(H * 0.04),) * 2)
            if len(faces):
                x, y, w, h = max(faces, key=lambda f: f[2] * f[3])
                cy, fh = (y + h / 2) / H, h / H
                info["face"] = {"cx": round((x + w / 2) / W, 3), "cy": round(cy, 3), "h": round(fh, 3)}
                if fh < 0.09:
                    layout = "face_small_or_bubble"
                elif cy > 0.55:
                    layout = "split_face_bottom"
                elif cy < 0.35 and fh < 0.2:
                    layout = "split_face_top"
                else:
                    layout = "talking_head_full"
            else:
                layout = "broll_or_graphic"
            info["layout_guess"] = layout
            info["brightness"] = round(float(gray.mean()) / 255, 3)
        out.append(info)
    cap.release()
    return out


def _text_bands(video: Path, n_samples: int = 40, bands: int = 12) -> list[float]:
    """Rough on-screen-text density per horizontal band (top->bottom), 0..1.

    Text = dense, high-contrast small strokes. Uses morphological gradient + closing,
    then counts wide, short connected regions."""
    cap = cv2.VideoCapture(str(video))
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
    hits = np.zeros(bands)
    for i in np.linspace(0, total - 1, n_samples).astype(int):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(i))
        ok, frame = cap.read()
        if not ok:
            continue
        gray = cv2.cvtColor(cv2.resize(frame, (360, 640)), cv2.COLOR_BGR2GRAY)
        grad = cv2.morphologyEx(gray, cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8))
        _, bw = cv2.threshold(grad, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
        closed = cv2.morphologyEx(bw, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (9, 1)))
        n, _, stats, _ = cv2.connectedComponentsWithStats(closed)
        for x, y, w, h, area in stats[1:]:
            if 8 <= h <= 40 and w > 2.5 * h and area / (w * h) > 0.45:
                hits[min(bands - 1, int((y + h / 2) / 640 * bands))] += 1
    cap.release()
    return [round(float(v), 3) for v in hits / max(hits.max(), 1)]


def _palette(video: Path, k: int = 5) -> list[str]:
    cap = cv2.VideoCapture(str(video))
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
    px = []
    for i in np.linspace(0, total - 1, 20).astype(int):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(i))
        ok, frame = cap.read()
        if ok:
            px.append(cv2.resize(frame, (32, 56)).reshape(-1, 3))
    cap.release()
    data = np.float32(np.vstack(px))
    _, labels, centers = cv2.kmeans(data, k, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0),
                                    3, cv2.KMEANS_PP_CENTERS)
    order = np.argsort(-np.bincount(labels.flatten()))
    return ["#%02x%02x%02x" % tuple(int(c) for c in centers[i][::-1]) for i in order]


def _audio_hits(wav: Path) -> dict:
    import librosa

    y, sr = librosa.load(str(wav), sr=22050, mono=True)
    onset_env = librosa.onset.onset_strength(y=y, sr=sr)
    tempo, beats = librosa.beat.beat_track(onset_envelope=onset_env, sr=sr)
    # Strong transients (SFX: whooshes, pops, dings) = onsets well above typical strength.
    onsets = librosa.onset.onset_detect(onset_envelope=onset_env, sr=sr, units="time")
    strength = onset_env[librosa.time_to_frames(onsets, sr=sr)] if len(onsets) else np.array([])
    strong = onsets[strength > np.percentile(onset_env, 97)] if len(onsets) else []
    dur = len(y) / sr
    return {
        "tempo_bpm": round(float(np.atleast_1d(tempo)[0]), 1),
        "strong_hits": [round(float(t), 2) for t in strong],
        "strong_hits_per_min": round(len(strong) / dur * 60, 1) if dur else 0,
    }


def analyze_reference(url: str, force: bool = False) -> dict:
    video, meta = download(url)
    out = video.parent
    console.print(f"[cyan]{meta.get('title')}[/] ({meta.get('channel')})")
    info = media_info(video)

    proxy = out / "proxy.mp4"
    if force or not proxy.exists():
        run(["ffmpeg", "-y", "-i", str(video), "-vf", "scale=540:-2,fps=30,format=yuv420p",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "24", "-c:a", "aac", "-b:a", "128k", str(proxy)])
    wav = out / "audio.wav"
    if force or not wav.exists():
        run(["ffmpeg", "-y", "-i", str(video), "-vn", "-ac", "2", "-ar", "48000", str(wav)])

    console.print("  shots...")
    scenes = visual_mod.scenes(proxy, threshold=24.0)
    shots = [(s["start"], s["end"]) for s in scenes] or [(0.0, info.duration)]
    shot_info = _shot_faces(proxy, shots)
    durs = np.array([e - s for s, e in shots])
    layouts: dict[str, float] = {}
    for si in shot_info:
        layouts[si.get("layout_guess", "?")] = layouts.get(si.get("layout_guess", "?"), 0) + si["dur"]

    console.print("  text bands, palette, audio...")
    aud = audio_mod.analyze_audio(wav)
    profile = {
        "source": meta,
        "media": {"width": info.width, "height": info.height, "fps": info.fps, "duration": info.duration},
        "pacing": {
            "shots": len(shots),
            "cuts_per_min": round((len(shots) - 1) / info.duration * 60, 1),
            "avg_shot_s": round(float(durs.mean()), 2),
            "median_shot_s": round(float(np.median(durs)), 2),
            "min_shot_s": round(float(durs.min()), 2),
            "max_shot_s": round(float(durs.max()), 2),
        },
        "layout_time_share": {k: round(v / info.duration, 3) for k, v in
                              sorted(layouts.items(), key=lambda kv: -kv[1])},
        "text_density_by_band": _text_bands(proxy),
        "palette": _palette(proxy),
        "audio": {"loudness": aud["loudness"], "speech_level_dbfs": aud["speech_level_dbfs"],
                  "noise_floor_dbfs": aud["noise_floor_dbfs"], **_audio_hits(wav)},
        "shots_detail": shot_info,
    }

    console.print("  contact sheets...")
    long_form = info.duration > 120
    frames_mod.contact_sheets(proxy, out, every=4.0 if long_form else 0.5)
    if long_form:  # the hook decides retention: look at the first minute in detail
        hook = out / "hook"
        hook.mkdir(exist_ok=True)
        clip = out / "hook.mp4"
        run(["ffmpeg", "-y", "-t", "60", "-i", str(proxy), "-c", "copy", str(clip)])
        frames_mod.contact_sheets(clip, hook, every=1.0)
        clip.unlink(missing_ok=True)
    _shot_strip(proxy, shots, out / "shots.jpg", landscape=info.width > info.height)
    write_json(out / "profile.json", profile)
    return profile


def _shot_strip(video: Path, shots: list[tuple[float, float]], path: Path, cols: int = 8,
                landscape: bool = False) -> None:
    """One labelled thumbnail per shot (midpoint); at most 64, spread over the whole video."""
    from PIL import Image, ImageDraw

    cap = cv2.VideoCapture(str(video))
    thumbs = []
    tw, th = (320, 180) if landscape else (180, 320)
    if len(shots) > 64:
        idx = np.linspace(0, len(shots) - 1, 64).round().astype(int)
        shots = [shots[i] for i in idx]
    for s, e in shots:
        cap.set(cv2.CAP_PROP_POS_MSEC, (s + e) / 2 * 1000)
        ok, frame = cap.read()
        if ok:
            img = Image.fromarray(cv2.cvtColor(cv2.resize(frame, (tw, th)), cv2.COLOR_BGR2RGB))
            ImageDraw.Draw(img).rectangle([0, 0, 120, 20], fill="black")
            ImageDraw.Draw(img).text((3, 3), f"{s:.1f}s +{e - s:.1f}", fill=(255, 220, 0),
                                     font=frames_mod._font(14))
            thumbs.append(img)
    cap.release()
    if not thumbs:
        return
    rows = (len(thumbs) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw, rows * th), "black")
    for i, t in enumerate(thumbs):
        sheet.paste(t, ((i % cols) * tw, (i // cols) * th))
    sheet.save(path, quality=85)
