# yte: AI-assisted YouTube Shorts editor

Python + FFmpeg + Remotion. No GUI editor. Every edit is a JSON file you can read, diff and re-render.

## One-time setup (already done on this PC)

```powershell
python -m venv .venv; .\.venv\Scripts\python.exe -m pip install -e .
cd remotion; npm install; cd ..
.\.venv\Scripts\yte.exe doctor
```

## Editing a new video

```powershell
# 1. Create a project (copies files; originals are never modified)
.\.venv\Scripts\yte.exe new 02-myvideo --src "D:\clips\take1.mp4" -b "D:\shots\screen1.png" -b "D:\shots\screen2.png" --language ta

# 2. Analyze: transcript (Whisper), loudness, silences, face track, colour stats, contact sheets (~7 min on this CPU)
.\.venv\Scripts\yte.exe analyze 02-myvideo            # add --model medium for ~3x faster, less accurate Tamil

# 3. Ask Claude Code to write projects/02-myvideo/edit_plan.json + corrections.json
#    (it reads work/analysis_summary.md, transcript and contact sheets, then picks layouts, titles, highlights, SFX)

# 4. Build the timeline and check the report (pacing, warnings, caption list)
.\.venv\Scripts\yte.exe build 02-myvideo               # -> timeline.json, work/timeline_report.md

# 5. Preview
.\.venv\Scripts\yte.exe rough 02-myvideo               # 30-second FFmpeg preview with layout labels
.\.venv\Scripts\yte.exe stills 02-myvideo --at 1.5 --at 8   # real Remotion frames, ~15 s each

# 6. Final render: graphics, audio mix, delivery encode, captions .srt, QC report
.\.venv\Scripts\yte.exe render 02-myvideo              # -> output/02-myvideo_vN.mp4 (+ .qc.md, .ta.srt, .edit.json)
```

Audio-only changes (music/SFX/levels) reuse the rendered graphics, so they take seconds instead of minutes.

## Studying a new reference style

```powershell
.\.venv\Scripts\yte.exe ref "https://youtube.com/shorts/XXXXXXXXXXX"   # -> cache/references/<id>/profile.json + sheets
```
Then ask Claude Code to merge it into a style under `styles/`. Reference footage is for analysis only and is never reused.

## Where things live

| Path | What |
|---|---|
| `editor/` | Python package (CLI in `editor/cli.py`) |
| `editor/analyze/` | transcript, audio, visual, contact sheets |
| `editor/edit/` | cuts, captions, layout geometry, timeline build, rough preview |
| `editor/grade.py` | self-calibrating colour grade |
| `editor/audio_mix.py` | voice chain, SFX alignment, ducked music, two-pass loudness |
| `editor/export.py`, `editor/qc.py` | YouTube-spec delivery encode and 19 automatic checks |
| `remotion/src/` | compositions: layouts, face bubble, highlights, titles, captions |
| `styles/tamil-tech-mix.json` | default style (pacing, safe zones, fonts, colours, audio levels) |
| `assets/sfx`, `assets/music` | license-tracked libraries (see each `manifest.json`) |
| `projects/<name>/` | `edit_plan.json`, `corrections.json`, `timeline.json`, `work/`, `output/` |

## Key files per project

- `edit_plan.json`: creative decisions in **source** seconds: `beats` (layout + screenshot + highlight boxes + crop), `titles`, `sfx`, `emphasis_words`, `music`, optional `grade` overrides.
- `corrections.json`: transcript fixes `{"find": "...", "replace": "..."}` applied before captions.
- `timeline.json`: generated; the exact render spec in **output** seconds. Don't hand-edit; change the plan and rebuild.

## Audio licences

All bundled SFX/music are from Mixkit (Mixkit Sound Effects / Stock Music Free License): fine for YouTube,
no attribution needed; do not redistribute the files on their own or register them with Content ID.
If a video gets a claim, forward it to Mixkit support (see https://mixkit.co/license/).
