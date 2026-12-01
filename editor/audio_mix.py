"""Final audio mix: voice chain + SFX cues + ducked music bed + two-pass loudness.

Asset libraries (curated, license-tracked):
  assets/sfx/manifest.json    {"items": [{"file", "kind", "gain_db"?, "title", "source", "license"}]}
  assets/music/manifest.json  {"items": [{"file", "title", "mood", "bpm", "gain_db"?, "start"?, "source", "license"}]}

Levels: voice is pre-levelled to VOICE_LUFS, music to VOICE_LUFS + bed offset, SFX
peaks to cue gain_db (dBFS). The final mix gets a linear two-pass loudnorm.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from editor.media import console, run
from editor.project import ROOT, Project, read_json, write_json
from editor.timeline import Timeline

VOICE_LUFS = -16.0
SFX_DIR = ROOT / "assets" / "sfx"
MUSIC_DIR = ROOT / "assets" / "music"


# ---------------------------------------------------------------- measurements
def measure_loudness(path: Path) -> dict:
    proc = run(["ffmpeg", "-hide_banner", "-nostats", "-v", "info", "-i", str(path),
                "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"])
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", proc.stderr, re.S)
    return json.loads(m.group(0)) if m else {}


def peak_db(path: Path) -> float:
    proc = run(["ffmpeg", "-hide_banner", "-nostats", "-v", "info", "-i", str(path),
                "-af", "volumedetect", "-f", "null", "-"])
    m = re.search(r"max_volume:\s*(-?[\d.]+) dB", proc.stderr)
    return float(m.group(1)) if m else 0.0


def _cached(path: Path, key: str, fn):
    cache_path = ROOT / "cache" / "audio_levels.json"
    cache = read_json(cache_path) if cache_path.exists() else {}
    k = f"{path.resolve()}|{path.stat().st_mtime_ns}|{key}"
    if k not in cache:
        cache[k] = fn(path)
        write_json(cache_path, cache)
    return cache[k]


# ---------------------------------------------------------------- libraries
def load_manifest(d: Path) -> list[dict]:
    m = d / "manifest.json"
    items = read_json(m)["items"] if m.exists() else []
    return [i for i in items if (d / i["file"]).exists()]


FALLBACK = {"swoosh_up": "whoosh", "sweep": "whoosh", "glitch": "whoosh", "shutter": "click", "notify": "ding",
            "coin": "ding", "sparkle": "ding", "typing": "click", "scratch": "whoosh", "boing": "pop",
            "error": "click", "crowd": "pop", "riser": "whoosh"}


def pick_sfx(kind: str, n: int, lib: list[dict], seed: str = "") -> dict | None:
    """Deterministic rotation through variants of a kind (n = occurrence index). `seed` (the project
    name) shifts the starting variant, so different videos don't open with the same sounds."""
    import zlib

    pool = [i for i in lib if i["kind"] == kind]
    if not pool and kind in FALLBACK:
        pool = [i for i in lib if i["kind"] == FALLBACK[kind]]
    if not pool:
        return None
    pool.sort(key=lambda i: i["file"])
    off = zlib.crc32(f"{seed}:{kind}".encode()) % len(pool) if seed else 0
    return pool[(n + off) % len(pool)]


def pick_music(tl: Timeline, lib: list[dict], mood: str | None = None) -> dict | None:
    if tl.music.file:
        return next((i for i in lib if i["file"] == tl.music.file), {"file": tl.music.file})
    if not lib:
        return None
    if mood:
        for i in lib:
            if mood.lower() in (i.get("mood") or "").lower():
                return i
    return lib[0]


# ---------------------------------------------------------------- mix
def mix(proj: Project, tl: Timeline, voice: Path, *, music_mood: str | None = None) -> tuple[Path, dict]:
    work = proj.work
    a, dur = tl.audio, tl.duration
    sfx_lib, music_lib = load_manifest(SFX_DIR), load_manifest(MUSIC_DIR)
    report: dict = {"sfx_placed": [], "sfx_missing": [], "music": None}

    inputs = ["-i", str(voice)]
    f = []

    # Voice: level to VOICE_LUFS, then clean-up chain.
    vl = _cached(voice, "loud", measure_loudness)
    vgain = VOICE_LUFS - float(vl.get("input_i", VOICE_LUFS))
    chain = [f"volume={vgain:.2f}dB", f"highpass=f={a.highpass_hz}"]
    if a.denoise:
        chain.append("afftdn=nr=10:nf=-45")
    chain += [f"equalizer=f=3500:t=q:w=1.2:g={a.presence_db}",
              f"acompressor=threshold=-20dB:ratio={a.compressor_ratio}:attack=5:release=90:makeup=1",
              "aformat=sample_rates=48000:channel_layouts=stereo",
              f"apad=whole_dur={dur:.3f}"]      # end screen: voice track continues as silence
    f.append(f"[0:a]{','.join(chain)},asplit=2[voice][key]")
    mix_ins = ["[voice]"]

    # SFX cues.
    counts: dict[str, int] = {}
    sfx_labels = []
    for cue in tl.sfx:
        item = (next((i for i in sfx_lib if i["file"] == cue.file), None) if cue.file else None)             or pick_sfx(cue.kind, counts.get(cue.kind, 0), sfx_lib, seed=tl.project)
        counts[cue.kind] = counts.get(cue.kind, 0) + 1
        if not item:
            report["sfx_missing"].append(f"{cue.kind}@{cue.t:.2f}")
            continue
        p = SFX_DIR / item["file"]
        idx = len(inputs) // 2
        inputs += ["-i", str(p)]
        g = cue.gain_db + item.get("gain_db", 0.0) - _cached(p, "peak", peak_db)
        # Align the sound's loudest moment (hit_offset) with the cue time.
        start = cue.t - float(item.get("hit_offset", 0.0))
        pre_trim = max(0.0, -start)
        ms = max(0, int(round(start * 1000)))
        lab = f"s{idx}"
        f.append(f"[{idx}:a]aformat=sample_rates=48000:channel_layouts=stereo,atrim=start={pre_trim:.3f},"
                 f"asetpts=PTS-STARTPTS,volume={g:.2f}dB,adelay={ms}|{ms}[{lab}]")
        sfx_labels.append(f"[{lab}]")
        report["sfx_placed"].append(f"{cue.kind}@{cue.t:.2f} {item['file']}")
    if sfx_labels:
        f.append(f"{''.join(sfx_labels)}amix=inputs={len(sfx_labels)}:normalize=0:duration=longest[sfx]")
        mix_ins.append("[sfx]")

    # Music bed, looped, levelled, faded, ducked under the voice.
    track = pick_music(tl, music_lib, music_mood)
    if track:
        p = MUSIC_DIR / track["file"]
        idx = len(inputs) // 2
        inputs += ["-stream_loop", "-1", "-ss", str(track.get("start", 0)), "-i", str(p)]
        ml = _cached(p, "loud", measure_loudness)
        mg = VOICE_LUFS + tl.music.gain_db + track.get("gain_db", 0.0) - float(ml.get("input_i", -14))
        fo = max(0.0, dur - tl.music.fade_out)
        f.append(f"[{idx}:a]aformat=sample_rates=48000:channel_layouts=stereo,atrim=0:{dur:.3f},asetpts=PTS-STARTPTS,"
                 f"volume={mg:.2f}dB,afade=t=in:d={tl.music.fade_in},afade=t=out:st={fo:.3f}:d={tl.music.fade_out}[mus]")
        f.append(f"[mus][key]sidechaincompress=threshold=0.03:ratio=4:attack=40:release=350:makeup=1[musd]")
        mix_ins.append("[musd]")
        report["music"] = track.get("title") or track["file"]
    else:
        f.append("[key]anullsink")

    f.append(f"{''.join(mix_ins)}amix=inputs={len(mix_ins)}:normalize=0:duration=first,"
             f"atrim=0:{dur:.3f},alimiter=limit=0.95:level=false[mix]")
    pre = work / "mix_pre.wav"
    console.print(f"[cyan]Mixing audio[/] (voice + {len(sfx_labels)} SFX + {'music' if track else 'no music'})...")
    run(["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(f), "-map", "[mix]",
         "-c:a", "pcm_s24le", "-ar", "48000", str(pre)])

    # Two-pass linear loudness normalisation.
    m = measure_loudness(pre)
    out = work / "mix.wav"
    ln = (f"loudnorm=I={a.target_lufs}:TP={a.true_peak_dbtp}:LRA=11:measured_I={m['input_i']}:"
          f"measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:"
          f"offset={m['target_offset']}:linear=true:print_format=summary")
    run(["ffmpeg", "-y", "-i", str(pre), "-af", ln, "-ar", "48000", "-c:a", "pcm_s24le", str(out)])
    final = measure_loudness(out)
    report["loudness"] = {"integrated_lufs": float(final["input_i"]), "true_peak_dbtp": float(final["input_tp"]),
                          "lra_lu": float(final["input_lra"])}
    write_json(work / "mix_report.json", report)
    return out, report
