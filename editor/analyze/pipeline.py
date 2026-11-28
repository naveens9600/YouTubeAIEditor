"""Run all analysis stages and write work/analysis.json + work/analysis_summary.md.

Stages are cached individually in work/analysis/*.json; pass `only`/`force` to rerun.
"""

from __future__ import annotations

import time
from pathlib import Path

from editor.analyze import audio as audio_mod
from editor.analyze import frames as frames_mod
from editor.analyze import transcribe as tr
from editor.analyze import visual as visual_mod
from editor.ingest import ingest
from editor.media import console
from editor.project import Project, read_json, write_json

STAGES = ("audio", "transcript", "visual", "scenes", "frames")


def run_analysis(proj: Project, *, force: bool = False, only: list[str] | None = None,
                 model: str = tr.DEFAULT_MODEL) -> dict:
    cfg = proj.load()
    media = ingest(proj, force=force)
    adir = proj.work / "analysis"
    adir.mkdir(parents=True, exist_ok=True)
    proxy, a48, a16 = proj.work / "proxy.mp4", proj.work / "audio_48k.wav", proj.work / "audio_16k.wav"

    def stage(name: str, fn):
        path = adir / f"{name}.json"
        if path.exists() and not force and (only is None or name not in only):
            return read_json(path)
        console.rule(f"[bold]{name}")
        t0 = time.time()
        data = fn()
        write_json(path, data)
        console.print(f"[green]✓ {name}[/] ({time.time() - t0:.0f}s)")
        return data

    results: dict = {"media": media}
    if media["has_audio"]:
        results["audio"] = stage("audio", lambda: audio_mod.analyze_audio(a48))
        results["transcript"] = stage("transcript", lambda: tr.transcribe(a16, cfg.get("language", "ta"), model))
        tr.write_srt(results["transcript"], proj.work / "transcript.srt")
        tr.write_text(results["transcript"], proj.work / "transcript.txt")
        results["speech"] = tr.speech_events(results["transcript"])
    results["visual"] = stage("visual", lambda: visual_mod.frame_stats(proxy))
    results["scenes"] = stage("scenes", lambda: visual_mod.scenes(proxy))
    results["frames"] = stage("frames", lambda: {"sheets": frames_mod.contact_sheets(proxy, adir)})

    compact = {k: v for k, v in results.items() if k not in ("visual",)}
    compact["visual_summary"] = results["visual"]["summary"]
    if "audio" in compact:
        compact["audio"] = {k: v for k, v in compact["audio"].items() if k != "envelope_db"}
    write_json(proj.work / "analysis.json", compact)
    (proj.work / "analysis_summary.md").write_text(summary_md(proj, results), encoding="utf-8")
    return results


def summary_md(proj: Project, r: dict) -> str:
    m = r["media"]
    L = [f"# Analysis: {proj.name}", "",
         "## Source",
         f"- {m['source']}: {m['width']}x{m['height']} {m['orientation']}, {m['fps']} fps"
         f"{' (VFR!)' if m['vfr'] else ''}, {m['duration']:.2f}s, {m['vcodec']}/{m['pix_fmt']}"
         f", rotation {m['rotation']}°", ""]
    if "audio" in r:
        a, ld = r["audio"], r["audio"].get("loudness", {})
        L += ["## Audio",
              f"- Loudness {ld.get('integrated_lufs')} LUFS, true peak {ld.get('true_peak_dbtp')} dBTP,"
              f" LRA {ld.get('lra_lu')} LU (target -14 LUFS / -1.5 dBTP)",
              f"- Noise floor {a['noise_floor_dbfs']} dBFS, speech {a['speech_level_dbfs']} dBFS,"
              f" SNR ≈ {a['snr_estimate_db']} dB",
              f"- Quiet gaps ≥0.25s: {len(a['silences'])} (total {sum(s['dur'] for s in a['silences']):.2f}s)", ""]
    if "speech" in r:
        s, t = r["speech"], r["transcript"]
        L += ["## Speech",
              f"- Whisper {t['model']}, language {t['language']} (p={t['language_prob']})",
              f"- {s['word_count']} words, {s['words_per_minute']} wpm, density {s['speech_density']},"
              f" speech {s['speech_start']}s → {s['speech_end']}s",
              f"- Pauses ≥0.35s: {len(s['pauses'])}; filler candidates: {len(s['filler_candidates'])};"
              f" low-confidence words: {len(s['low_confidence_words'])}", "",
              "### Transcript", ""]
        L += [f"- `{seg['start']:6.2f}–{seg['end']:6.2f}` {seg['text']}" for seg in t["segments"]]
        L.append("")
    v = r["visual"]["summary"]
    L += ["## Visual",
          f"- Brightness {v['brightness']}, contrast {v['contrast']}, saturation {v['saturation']},"
          f" sharpness {v['sharpness']}, motion {v['motion']}",
          f"- Face found in {v['face_detect_rate'] * 100:.0f}% of samples"
          + (f", centre ({v['face_cx_median']}, {v['face_cy_median']}), size {v['face_h_median']} of height"
             if v.get('face_cx_median') is not None else ""),
          f"- Flags: {', '.join(v['flags']) or 'none'}",
          f"- Shots detected: {len(r['scenes'])}", "",
          "## Contact sheets", ""]
    L += [f"- work/analysis/{s}" for s in r["frames"]["sheets"]]
    return "\n".join(L) + "\n"
