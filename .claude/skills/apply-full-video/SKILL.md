---
name: apply-full-video
description: Edit raw landscape takes (intro + main talking head) plus a phone screen recording into a finished 16:9 YouTube video for the Android Tamilan channel, using the yte pipeline and the tamil-tech-long style. Use when the user gives a folder path and says "Full Video", "Apply Full Video", "long video", or names the full/16:9 format.
---

# Apply Full Video (16:9)

Same rules as `apply-shorts` (ask before installs/downloads, clarify doubts first, no commits unless asked, long jobs in the background).
First reference project: `projects/02-apollo247` (Apollo 24|7 app walkthrough, 2026-11-30). Use its `edit_plan.json` and `corrections.json` as templates.
Brand (channel name, handle, banner, neon magenta #FF3D9A) comes from `assets/brand/brand.json` automatically.

## 1. Inspect and ask

- List the files. Takes = landscape talking-head clips (Intro, Main, …). Screen recordings = vertical phone videos.
- `ffprobe` each one, make contact sheets, and check audio levels.
- Ask: transcription model (large-v3 ≈ 14× real time on this CPU: a 5-minute talk takes about 75 min; medium is about 3× faster, with more errors), privacy (default: blur ALL personal data), extras (intro card, end screen, …), whether the video is sponsored.

## 2. Create and analyze

```powershell
.\.venv\Scripts\yte.exe new NN-slug --src "<Intro>" --src "<Main>" -b "<screen recording>" --language ta --format full
.\.venv\Scripts\yte.exe analyze NN-slug        # background; joins the takes into work/program.mov first
```

## 3. Fix the transcript (Whisper drifts on long code-mixed Tamil)

- Read `work/analysis_summary.md`. Any stretch with Cyrillic, Korean, Greek or nonsense text: re-run it in short windows with a vocabulary prompt:
  `yte retranscribe NN-slug --start A --end B --prompt "<app words, brand, typical phrases>"` (~11× real time).
- Whisper can also invent English "translations" after Tamil sentences. Remove them with empty replacements in `corrections.json`.
- Write `corrections.json` (colloquial spellings, brand names). Mark guesses `"note": "please confirm"`.

## 4. Sync the screen recording (don't trust file timestamps)

Match 4–6 things the speaker says to the screen showing the same moment, using contact sheets of the recording (`work/screen/sheet_*.jpg`, 2 s steps). `"sync": {"<asset>": offset}` means asset_t = programme_t − offset. For 02-apollo247 the file timestamps implied 86 s; the content showed 19 s.
Set `"asset_limit"` so playback stops before lock screens, OTP notifications or the end of the recording.

## 5. Privacy blurs (mandatory check)

- Add `"blurs": {"<asset>": [{"rect": [x, y, w, h] (asset-normalized), "start", "end" (ASSET seconds), "label"}]}`.
- Cover: phone numbers, OTP text and digits, addresses, names, emails (keyboard suggestions!), pincodes, bill/order IDs. Blur whole flows (e.g. address entry) rather than chasing fields.
- Run `yte blur-audit NN-slug` (use `--start/--end` for a range) and LOOK at every sheet. Iterate until nothing personal is readable. Pause footer blurs while bill pop-ups are open so prices stay readable.

## 5b. Pick a fresh recipe (variety rule)

Read `styles/LIBRARY.md` and `styles/usage_log.json`. Choose the hook, layouts, card family, text family, transition accent, sound palette and music. These must differ from the previous video in at least 3 of those, and the music track must always change. Show the user the recipe as a short table and get an OK. Build any ⬜ module first, and say how long that adds. After delivery, append the recipe to `usage_log.json`.

## 6. Edit plan

Card beats (`spec_card`, `grid_reveal`, `compare_card`, `glass_card`, `montage`), the transitions `glitch`, `smash_zoom`, `flash` and `bw_flash`, and the title styles `pop3d` and `glow` are documented with JSON examples in `styles/LIBRARY.md` ("How to use the built modules"). Preview new designs with `python -m editor.lab <project> <spec.json>` before a full render.

- `beats` (SOURCE seconds):
  - `intro_card` (title + subtitle; kicker defaults to the channel name)
  - `phone_demo` steps: `"asset": <screen recording>`, `kicker` "STEP n", `title`, `subtitle`
  - gaps become `talking_head_full` with zooms
- `demos`: silent tapping stretches `{"src": [a, b], "speed": 3-4, "mute": true}`. Kept and sped up instead of cut; no subtitles inside.
- `titles` (top-right pills; e.g. Subscribe ask, outro), `sfx` (ding on savings), `music` (default `music_lofi_04_766.mp3` for calm walkthroughs), `end_screen` {title, subtitle = handle}, `thumbnail` {kicker, line1, line2, badge, `proof_time` = screen-recording second for thumbnail B}.

## 7. Build, check, render

```powershell
.\.venv\Scripts\yte.exe build NN-slug           # read work/timeline_report.md: no warnings, captions sensible
.\.venv\Scripts\yte.exe stills NN-slug --at <intro> --at <talking head> --at <each step> --at <end screen> --scale 0.5
.\.venv\Scripts\yte.exe render NN-slug          # background; about 10x real time on this laptop; QC must PASS
.\.venv\Scripts\yte.exe thumbs NN-slug          # two 1280x720 thumbnails (A face + text, B phone screenshot + bubble)
```
Check the stills by eye, especially that blurs are present on sensitive steps. Send the MP4, QC report, .srt and both thumbnails, then list corrections marked "please confirm".

## 8. Finalize only after the user confirms

`yte finalize NN-slug --dry-run`, then `yte finalize NN-slug`. Keeps one `_final` set plus thumbnails; other renders go to the Recycle Bin.

## Known pitfalls
- Lip sync (fixed 2026-11-30, render cut_algo 2): phone takes often start audio after video (Intro.mp4: +0.300 s). All src times are in the audio clock, so the cut reads the picture at src + av_offset, and every segment is cut frame-exact so rounding can't drift over many cuts. If the user reports lip sync, measure before changing anything (frame-match the cut against program.mov, cross-correlate audio).
- Remotion frame fetches time out on the long cut while Whisper uses the CPU (`--timeout=120000` is set). Avoid rendering during transcription.
- Hallucinated words inside cut silences are dropped by the build; overlapping Whisper segments are de-duplicated.
- The logo in `assets/brand` was upscaled from a 155 px screenshot. Ask for the original if it looks soft.
