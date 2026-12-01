---
name: apply-shorts
description: Edit a raw talking-head video plus screenshots into a finished YouTube Short using the yte pipeline and the approved tamil-tech-mix style. Use when the user gives a folder path (raw video, images, etc.) and says "Apply Shorts", "make a short from this folder", or similar.
---

# Apply Shorts

Edits a folder of raw material into a finished Short, the same way projects/01-short was edited and approved (2026-11-28).
Everything runs locally: `E:\YouTubeAIEditor\.venv\Scripts\yte.exe` (Python + FFmpeg + Remotion). Always set `$env:PYTHONIOENCODING='utf-8'` in PowerShell before running yte.

Ground rules (user preferences):
- No new installs or downloads without explaining what, where from and how big, and getting approval. The existing Mixkit SFX/music in `assets/` is already approved.
- If something is unclear (which file is the main video, language, what a screenshot shows), ask before applying.
- Don't commit to git unless asked.
- Keep a task list and report progress at each step. Run long commands (analyze, render) in the background.

## 1. Inspect the folder

- List the files. Main video = the largest video file. If there are several takes, ask which to use, or whether to join them (multi-clip isn't supported yet).
- `ffprobe` the video: orientation, duration, fps, rotation. Vertical is expected; ask if it's horizontal.
- Read every image (Read tool) and note what each shows and its pixel size. These become B-roll proof shots.
- Pick the next project name: `NN-<short-slug>` (look at the existing `projects/` folder).

## 2. Create and analyze

```powershell
cd E:\YouTubeAIEditor; $env:PYTHONIOENCODING='utf-8'
.\.venv\Scripts\yte.exe new <name> --src "<video>" -b "<img1>" -b "<img2>" --language ta
.\.venv\Scripts\yte.exe analyze <name>        # background; ~7 min per 30 s of audio on this CPU
```

Then read `projects/<name>/work/analysis_summary.md`, the word timings (`work/analysis/transcript.json`; print `word@start-end` per segment), and the contact sheets `work/analysis/sheet_*.jpg`.

## 3. Write corrections.json

Whisper mishears Tamil and brand names. Fix with whole-word-sequence replacements:
```json
[{ "find": "GEO Cloud Game", "replace": "JioGames Cloud", "note": "brand per screenshots" },
 { "find": "auto pay", "replace": "AutoPay" }]
```
Use the screenshots for brand spelling. Mark uncertain fixes with `"note": "please confirm"` and list them for the user at the end.

## 3b. Pick a fresh recipe (variety rule)

Read `styles/LIBRARY.md` and `styles/usage_log.json`. Choose the hook, layouts, card family, text family, transition accent, sound palette and music. These must differ from the previous video in at least 3 of those, and the music track must always change. Show the user the recipe as a short table and get an OK. After delivery, append the recipe to `usage_log.json`.

## 4. Write edit_plan.json (the creative pass)

Template: `projects/01-short/edit_plan.json`. All times are SOURCE seconds (from the transcript).
- **beats**: map each spoken step to the screenshot that proves it. Layouts:
  - `proof_with_bubble`: **hook** (first sentence) and "result" screens. For tall phone screenshots add `"crop": [x, y, w, h]` (normalized) of the useful card so it shows large.
  - `split_proof`: screenshot on top, face below. Use when the speaker explains a screen ("open link, enter number").
  - `fullscreen_proof`: a single action ("tap this button"). Set `focus` so the target stays in view.
  - `graphic_card`: payoff or summary beat (big title, face bubble top-centre).
  - Gaps between beats automatically become `talking_head_full` with a zoom cycle.
- **highlights**: `rect` in the ORIGINAL image's normalized coords = pixel box ÷ image width/height (measure from the image), `src_at` = when the word is spoken. Build converts them if a crop is used.
- **titles**: 1 per beat at most, ≤ 2 per 10 s. Short text (≤ ~16 chars per line), no emoji (the fonts lack them). Variants: `brand` (hook), `default`, `success` (free/win), `warning` (red, e.g. "AutoPay-ஐ / DELETE பண்ணுங்க!").
- **sfx**: extra cues only (`click` on taps, `ding` on free/success, `impact` on warnings). Whooshes on layout changes and pops on titles/highlights are added automatically.
- **emphasis_words**: key words shown in yellow in captions.
- **music**: `{"file": "music_better_times_173.mp3"}` by default. See `assets/music/manifest.json` for the other tracks.
- Optional `"grade": {...}` overrides (e.g. `"warmth": 0`).

## 5. Build, check, iterate

```powershell
.\.venv\Scripts\yte.exe build <name>     # read work/timeline_report.md
```
Fix until there are **no warnings** and the longest static stretch is ≤ 4 s: adjust beats/titles, or add a title split or extra beat to break up long static holds.

```powershell
.\.venv\Scripts\yte.exe stills <name> --at <hook t> --at <each layout mid> --at <card t>
```
Tile the stills and LOOK at them. Check that:
- captions and titles don't cover the face, highlight boxes, bubble or buttons
- titles stay on 1–2 lines
- highlight boxes land on the right element
- no layout looks empty or muddy

Fix and re-check. A rough FFmpeg preview is available with `yte rough <name>`.

## 6. Render and QC

```powershell
.\.venv\Scripts\yte.exe render <name>    # background; ~4–5 min for a 30 s Short
```
The output is `projects/<name>/output/<name>_vN.mp4`, plus `.qc.md`, `.ta.srt` and `.edit.json`. QC must report **PASSED (19/19)**. If anything fails, fix the cause and re-render (audio-only changes reuse the graphics). Grab a frame or two from the final file to confirm, then send the MP4 to the user.

## 6b. Thumbnails (always)

Add to edit_plan.json: `"thumbnail": {"kicker": "<brand/topic>", "line1": "<big word>", "line2": "<payoff word>", "badge": "<short Tamil CTA>", "accent": "#22C55E"}`, then:
```powershell
.\.venv\Scripts\yte.exe thumbs <name>   # -> output/<name>_thumb_A_face.jpg and _thumb_B_proof.jpg (1080x1920)
```
A = speaker full-bleed with huge hook text; B = tilted proof screenshot with a face bubble. The first highlight (codes etc.) is blurred automatically in B.
Tile both and check: text not covered by the bubble, no empty half, the face frame looks good (eyes open). Send both to the user.

## 7. Report and ask

Summarize: length before → after, cuts, layout plan, titles, music, loudness, QC. Then ask about:
- corrections marked "please confirm"
- any codes, phone numbers, personal data or third-party sites visible in screenshots (offer to blur)
- whether to add an end call-to-action
- anything about the content that should be verified before publishing (e.g. offers asking viewers for personal data or payments)

## 8. Finalize (ONLY after the user confirms the final version)

Show the plan first, then run it after the user says yes:
```powershell
.\.venv\Scripts\yte.exe finalize <name> --dry-run          # lists what is kept and what is recycled
.\.venv\Scripts\yte.exe finalize <name> [--version N]      # default: latest version
```
Keeps one set: `<name>_final.mp4` + `.ta.srt` + `.qc.md/.qc.json` + `.edit.json` + both thumbnails. Old versions and the rough cut go to the **Recycle Bin** (recoverable), never a hard delete.

## Known pitfalls (already handled in code; re-check after changes)

- Phone footage is VFR, rotated and full-range. `prepare_cut` makes a CFR, upright, BT.709 limited-range cut.
- Whisper word times have no gaps, so cuts come from the audio-energy silences (`edit/cuts.py`).
- A caption starting just before a layout change gets nudged to the boundary, and placement uses the layout at its midpoint.
- The face sits high in the frame, so titles in talking-head shots go to y≈0.42 automatically. Don't force y=0.16 there.
- Music bed `-9` (un-ducked) gives ~18 LU under the voice while talking. Re-measure if you change the track.
- The grade self-calibrates on 4 frames (target saturation 0.27, brightness unchanged). Don't hand-tune vibrance.
