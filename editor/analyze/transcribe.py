"""Speech-to-text with word-level timestamps (faster-whisper, CPU)."""

from __future__ import annotations

import os
import time
from pathlib import Path

from editor.media import console
from editor.project import MODELS

DEFAULT_MODEL = "large-v3"   # best accuracy for Tamil; ~3 GB download on first use

# Common spoken fillers (Tamil + English). Matching is on the stripped word.
FILLERS = {
    "ம்ம்", "ம்", "ஆ", "ஆஆ", "அ", "ஏ", "அது", "அதாவது", "அப்புறம்", "வந்து", "சரி",
    "uh", "um", "umm", "hmm", "ah", "like", "so", "basically", "actually",
}


def _fmt_srt(t: float) -> str:
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def transcribe(wav16: Path, language: str = "ta", model_name: str = DEFAULT_MODEL) -> dict:
    from faster_whisper import WhisperModel

    console.print(f"[cyan]Loading Whisper '{model_name}'[/] (first run downloads it into models/)...")
    t0 = time.time()
    model = WhisperModel(model_name, device="cpu", compute_type="int8",
                         download_root=str(MODELS / "whisper"),
                         cpu_threads=os.cpu_count() or 4)
    console.print(f"  loaded in {time.time() - t0:.0f}s. Transcribing...")

    # Pass samples directly: faster-whisper's own decoder (PyAV) breaks with av>=15.
    import soundfile as sf
    audio, sr = sf.read(str(wav16), dtype="float32")
    if sr != 16000:
        raise ValueError(f"Expected 16 kHz audio, got {sr} Hz: {wav16}")
    if audio.ndim > 1:
        audio = audio.mean(axis=1)

    t0 = time.time()
    segments_iter, info = model.transcribe(
        audio, language=language, task="transcribe",
        beam_size=5, word_timestamps=True, vad_filter=True,
        vad_parameters={"min_silence_duration_ms": 300},
        condition_on_previous_text=False,
    )
    segments = []
    for seg in segments_iter:
        words = [{"start": round(w.start, 3), "end": round(w.end, 3),
                  "word": w.word.strip(), "prob": round(w.probability, 3)}
                 for w in (seg.words or []) if w.word.strip()]
        segments.append({"id": seg.id, "start": round(seg.start, 3), "end": round(seg.end, 3),
                         "text": seg.text.strip(), "avg_logprob": round(seg.avg_logprob, 3),
                         "no_speech_prob": round(seg.no_speech_prob, 3), "words": words})
        console.print(f"  [{seg.start:6.2f} → {seg.end:6.2f}] {seg.text.strip()}")
    console.print(f"  transcribed in {time.time() - t0:.0f}s")

    return {"model": model_name, "language": info.language,
            "language_prob": round(info.language_probability, 3),
            "duration": round(info.duration, 3), "segments": segments}


def speech_events(transcript: dict, pause_min: float = 0.35, low_prob: float = 0.4) -> dict:
    """Derive cut candidates: pauses between words, fillers, low-confidence words."""
    words = [w for s in transcript["segments"] for w in s["words"]]
    pauses, fillers, uncertain = [], [], []
    for prev, cur in zip(words, words[1:]):
        gap = cur["start"] - prev["end"]
        if gap >= pause_min:
            pauses.append({"start": prev["end"], "end": cur["start"], "dur": round(gap, 3)})
    for w in words:
        key = w["word"].strip(".,!?…\"'").lower()
        if key in FILLERS:
            fillers.append(w)
        if w["prob"] < low_prob:
            uncertain.append(w)
    speech_time = sum(w["end"] - w["start"] for w in words)
    span = (words[-1]["end"] - words[0]["start"]) if words else 0
    return {
        "word_count": len(words),
        "speech_start": words[0]["start"] if words else None,
        "speech_end": words[-1]["end"] if words else None,
        "words_per_minute": round(len(words) / span * 60, 1) if span else 0,
        "speech_density": round(speech_time / span, 3) if span else 0,
        "pauses": pauses, "filler_candidates": fillers, "low_confidence_words": uncertain,
    }


def write_srt(transcript: dict, path: Path) -> None:
    lines = []
    for i, s in enumerate(transcript["segments"], 1):
        lines += [str(i), f"{_fmt_srt(s['start'])} --> {_fmt_srt(s['end'])}", s["text"], ""]
    path.write_text("\n".join(lines), encoding="utf-8")


def write_text(transcript: dict, path: Path) -> None:
    out = [f"[{s['start']:6.2f}-{s['end']:6.2f}] {s['text']}" for s in transcript["segments"]]
    path.write_text("\n".join(out) + "\n", encoding="utf-8")
