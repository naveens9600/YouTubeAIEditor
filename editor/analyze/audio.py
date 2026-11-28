"""Audio analysis: loudness (EBU R128), silences, and an energy envelope."""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import soundfile as sf

from editor.media import run

ENVELOPE_HZ = 20  # samples per second of the RMS envelope


def loudness(path: Path) -> dict:
    """Integrated loudness, true peak, loudness range via ffmpeg loudnorm (pass 1)."""
    proc = run(["ffmpeg", "-hide_banner", "-nostats", "-v", "info", "-i", str(path),
                "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"])
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", proc.stderr, re.S)
    if not m:
        return {}
    d = json.loads(m.group(0))
    return {
        "integrated_lufs": float(d["input_i"]),
        "true_peak_dbtp": float(d["input_tp"]),
        "lra_lu": float(d["input_lra"]),
        "threshold_lufs": float(d["input_thresh"]),
    }


def envelope(path: Path) -> tuple[np.ndarray, float]:
    """RMS envelope in dBFS at ENVELOPE_HZ, plus an estimated noise floor (dBFS)."""
    audio, sr = sf.read(str(path), dtype="float32", always_2d=True)
    mono = audio.mean(axis=1)
    hop = sr // ENVELOPE_HZ
    n = len(mono) // hop
    frames = mono[: n * hop].reshape(n, hop)
    rms = np.sqrt((frames ** 2).mean(axis=1) + 1e-12)
    db = 20 * np.log10(rms + 1e-12)
    noise_floor = float(np.percentile(db, 5))
    return db, noise_floor


def silences(db: np.ndarray, noise_floor: float, speech_level: float,
             min_dur: float = 0.25) -> tuple[list[dict], float]:
    """Find quiet stretches. Threshold sits between noise floor and speech level."""
    thresh = noise_floor + 0.35 * (speech_level - noise_floor)
    quiet = db < thresh
    out, start = [], None
    for i, q in enumerate(np.append(quiet, False)):
        if q and start is None:
            start = i
        elif not q and start is not None:
            s, e = start / ENVELOPE_HZ, i / ENVELOPE_HZ
            if e - s >= min_dur:
                out.append({"start": round(s, 2), "end": round(e, 2), "dur": round(e - s, 2)})
            start = None
    return out, float(thresh)


def analyze_audio(wav48: Path) -> dict:
    db, floor = envelope(wav48)
    speech_level = float(np.percentile(db, 75))
    sil, thresh = silences(db, floor, speech_level)
    return {
        "loudness": loudness(wav48),
        "noise_floor_dbfs": round(floor, 1),
        "speech_level_dbfs": round(speech_level, 1),
        "snr_estimate_db": round(speech_level - floor, 1),
        "silence_threshold_dbfs": round(thresh, 1),
        "silences": sil,
        "envelope_hz": ENVELOPE_HZ,
        "envelope_db": [round(float(x), 1) for x in db],
    }
