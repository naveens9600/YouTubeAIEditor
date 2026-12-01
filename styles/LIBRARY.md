# Style library: Android Tamilan

A catalogue of editing **modules** (hooks, layouts, text styles, transitions, sound palettes), learned from reference videos and online research.
Every new video combines modules in a **new** way. See "Variety rules" at the bottom.
Profiles (pacing and layout numbers) are in `styles/refs/<id>.json`. Frames and contact sheets are in `cache/references/<id>/` (private study only).

## Reference set

The first five references were studied on 2026-11-30. The earlier references are EvcMeUatSZg (MrTT tech news, the basis of `tamil-tech-long`) and the two Shorts behind `tamil-tech-mix`.

| # | Video | Channel | Length | Cuts/min | Look in one line |
|---|---|---|---|---|---|
| R1 | Xe41k3MnP_A, GTA "Kanishq Heist" | A2D Channel | 16:02 | **27.8** (fast) | Multi-host studio podcast plus gameplay, a B&W cold-open montage, chunky 3D word pops, a picture-in-picture reaction cam |
| R2 | KUYFvuFgjPQ, "World in 3025" | Madan Gowri | 6:27 | 11.9 | Solo talker on green, circle-framed face over full-screen AI art, a big numbered countdown, no subtitles |
| R3 | jzBMLsWzilI, "Smartphones December" | Tamil Tech MrTT | 6:09 | 11.1 | Cosy set, "VANAKKAM" glow text, clean light **product spec cards**, a grid reveal, smash zooms |
| R4 | _CxScFjquss, "Forget Prompts" | The AI Dude - Tamil | 8:41 | 11.6 | Two-angle talker, a cinematic logo ident after the hook, **dark purple glass UI cards** (numbered methods, prompt cards) |
| R5 | qkdxMr1yhPI, "Starship catch" | Engineering Facts | 17:47 | 18.8 | Tall condensed **question titles** beside the presenter, 2- and 3-up B-roll panels, a graph-paper diagram card, stats cards |

Shared traits across all five:
- **Music bed under the whole video.** No silent stretch was measured; quiet moments sit only 3–6 dB below speech. Ours is much lower.
- **A visual change every 2–5 s** (median shot 1.7–4.0 s).
- **Presenter on screen 13–91% of the time.**

## Module catalogue

Status key: ✅ built in yte · 🟡 partly built · ⬜ to build. Refs say where each module was seen.

### A. Hooks (first 0–30 s)

| Module | Description | Refs | Status |
|---|---|---|---|
| hook.cold_open_montage | 3–6 quick flash-forward shots of the payoff (B&W or desaturated), then the title or ident | R1, R5 | ✅ `montage` |
| hook.result_first | Show the final result first (price drop, finished screen), then "how? let's see" | research | 🟡 (thumbnail proof frame) |
| hook.glow_greeting | A big glowing word ("VANAKKAM" / topic word) behind or over the presenter for about 1 s | R3 | ✅ title `style: glow` |
| hook.extreme_closeup | Open on a 140% punch-in of the face for the first line, then cut wide | R2 | 🟡 (zooms exist) |
| hook.question_title | Tall condensed question text beside the presenter ("WHY …?"), with a 2-colour word highlight | R5 | ⬜ |
| hook.news_clipping | A headline or article screenshot on a coloured backdrop as proof | R1, R3 | ⬜ |
| ident.logo_sting | 1–2 s channel ident after the hook (logo build or strip-photo reveal) | R4 | 🟡 (intro_card) |

### B. Presenter layouts

| Module | Description | Refs | Status |
|---|---|---|---|
| layout.talking_head_full | Full frame with a zoom cycle | all | ✅ |
| layout.two_angle | Alternate a wide shot and a tight crop (fake second camera) on sentence changes | R4 | 🟡 (zoom cycle) |
| layout.circle_face_over_bg | Face in a ring-bordered circle over full-screen B-roll or an image | R2, R5 | ⬜ |
| layout.split_face_side | Face on one side, image or B-roll on the other (50/50) | R2 | 🟡 (topic_split) |
| layout.phone_demo | Left panel with title and phone mockup, presenter on the right | MrTT | ✅ |
| layout.pip_reaction | Screen or B-roll full frame, presenter in a rounded corner box | R1, R5 | ⬜ |
| layout.multi_panel_broll | 2-up or 3-up vertical B-roll panels with thin gold dividers | R5 | ⬜ |

### C. Info cards and motion graphics

| Module | Description | Refs | Status |
|---|---|---|---|
| card.spec_light | White or cream card: product image left, title with a brand-colour word, icon spec list, "Expected launch / price" stamps | R3 | ✅ `spec_card` |
| card.glass_dark | Dark purple or navy glassmorphism panels, numbered 01–05 chips, glowing orb, typed prompt text | R4 | ✅ `glass_card` (steps/tools/prompt/statement) |
| card.grid_reveal | Items pop into a grid one by one (e.g. "Upcoming smartphones") | R3 | ✅ `grid_reveal` |
| card.numbered_countdown | Huge yellow 3D numeral at the side for list items 1…N | R2 | ⬜ |
| card.chapter | Black or brand card with "SECTION / subtitle" for 1–2 s | R3 | 🟡 (STEP kicker) |
| card.diagram_grid | Graph-paper background, labelled object and a big stat ("3675 METRIC TONS") | R5 | ⬜ |
| card.stat_glass | A single big number with a small chart in a glass card | R5 | ⬜ |
| card.compare | "Worth the wait?" 2-up comparison, or a "Next in line" row | R3 | ✅ `compare_card` |
| tag.label_pill | Small coloured pills naming what's on screen ("GAMEPLAY", "DISCLAIMER", "CUTSCENES") | R1 | 🟡 (title pills) |
| tag.lower_third_note | A small white card bottom-left with a 1-line fact | R3 | ⬜ |
| cta.subscribe_pill | Animated Subscribe or "SQUAD" pill, lower centre or corner | R2, R4 | ✅ |
| end.screen | End screen with banner and 2 watch-next slots | own | ✅ |

### D. Text styles (pick one family per video)

| Module | Look | Refs | Status |
|---|---|---|---|
| text.subtitle_box | 2-line boxed Tamil subtitles at the bottom | own | ✅ |
| text.keyword_pop | 1–3 word chunky italic 3D words with a drop shadow, popping near the face | R1 | ✅ title `style: pop3d` |
| text.condensed_question | Tall condensed caps (Anton or Bebas style), white with one coloured word | R5 | ⬜ |
| text.tamil_chrome | Stylised Tamil display word (chrome, blue or gold) for big moments | R5 | ⬜ (needs Tamil display font) |
| text.none | No running subtitles (R2 style) when the talk is simple; key words only | R2 | ✅ (config) |

### E. Transitions

| Module | Use | Refs | Status |
|---|---|---|---|
| tr.hard_cut | Default inside a section | all | ✅ |
| tr.smash_zoom | Fast zoom with motion blur and colour smear into a product shot | R3 | ✅ |
| tr.glitch | 4–6 frame RGB-split glitch on topic change | R3 | ✅ |
| tr.slide | Panel slides in at a section start | own | ✅ |
| tr.bw_flash | Desaturate plus flash for flashbacks or "what went wrong" | R1 | ✅ (also `flash`) |
| tr.strip_reveal | Vertical photo strips sliding (for idents) | R4 | ⬜ |

### F. Sound palettes (rotate; never reuse the previous video's set)

Rules of thumb (research, plus the "music always on" measurement above):
- **Music:** runs the whole video. Duck it under the voice to about −14 to −18 dB relative to speech, not −24. Change the track or energy per chapter. Cut the music 0.5–1 s before a big reveal, then hit.
- **SFX:** whoosh on section transitions, pop or click on text and UI cards, riser into reveals, impact on the payoff, ding or coin on savings. **Never on every cut:** roughly 1 SFX every 8–15 s on average.

| Palette | Music mood | SFX set | Fits |
|---|---|---|---|
| sound.calm_tutorial | Lo-fi or soft corporate | soft pop, UI click, light whoosh, ding | app walkthroughs (used: 02-apollo247) |
| sound.news_energy | Upbeat tech or electronic | whoosh, glitch, camera shutter, riser and impact | launches, news, "upcoming" lists |
| sound.cinematic_explainer | Cinematic ambient, then a pulse | deep boom, riser, swish, typing | science or why-explainers (R5 vibe) |
| sound.comedy_reaction | Quirky or playful | boing, record scratch, cartoon pop, crowd "ooh" | fun, reaction or meme moments (R1 vibe) |
| sound.premium_review | Minimal, warm piano or synth | soft swoosh, click, subtle shimmer | single-product reviews (R3 vibe) |

## How to use the built modules (edit_plan.json, 16:9 format)

Cards are beats with `"layout"` and a `"card"` object. Image paths are project-relative.
`"card": {"pip": true}` adds the presenter in a box at the bottom right.
Reveals start at `card.delay` (0.4 s) and step by `card.stagger` (0.35 s). Matching SFX are placed automatically: pops on grid items, clicks on rows and chips, a ding on stamps or the winner, typing on prompts, and a shutter on montage cuts.

```json
{"src": [40, 52], "layout": "spec_card", "transition_in": "smash_zoom", "card": {
  "kicker": "Launch", "title": "Motorola Razr Flex", "accent": "Razr Flex", "image": "input/razr.png", "pip": true,
  "specs": [{"icon": "display", "text": "6.9\" 165Hz OLED"}, {"icon": "chip", "text": "Snapdragon 8 Gen 5"}],
  "stamps": [{"label": "Expected launch", "value": "Dec 2026"}, {"label": "Expected price", "value": "₹1.2L"}]}}
{"layout": "grid_reveal", "card": {"kicker": "December 2026", "title": "Upcoming Phones", "accent": "Phones",
  "items": [{"image": "...", "label": "iQOO 16", "sub": "₹55K"}], "cols": 4}}
{"layout": "compare_card", "card": {"title": "Worth the Wait?", "accent": "Wait?", "a": {"image": "...", "name": "A", "sub": "₹50K"},
  "b": {...}, "rows": [["Price", "₹50K", "₹70K", "a"]], "winner": "a"}}
{"layout": "glass_card", "card": {"variant": "steps", "title": "...", "items": [{"label": "Login", "sub": "OTP"}], "active": 2}}
   variants: steps | tools (items: {icon|logo, label}) | prompt (label, header, text, cps) | statement (label, items)
{"layout": "montage", "card": {"shots": [{"asset": "work/program.mov", "asset_in": 140, "dur": 0.9, "text": "₹339?!"},
  {"asset": "input/broll/x.mp4", "asset_in": 12, "dur": 0.9, "bw": false}], "bw": true, "flash": true}}
```

Icons: display, chip, camera, battery, charge, storage, os, star, price, calendar, check, cross, speaker.
Transitions (`transition_in`): cut, slide_left, whip_blur, glitch, smash_zoom, flash, bw_flash. Each gets its own SFX type.
Titles: `{"src": [a, b], "primary": "SAVE ₹150", "secondary": "...", "style": "pop3d" | "glow" | "pill", "x": 0.73, "y": 0.34}`.
Preview any of these with no render: `python -m editor.lab <project> <spec.json>`. The example is `projects/02-apollo247/work/lab/spec.json`.
Cards are 16:9 only for now. Shorts still use the tamil-tech-mix layouts.

## Do not copy

- **Movie or comedy clips** (R1, R4 and R5 use Vadivelu or film cut-ins) and **celebrity face-swap memes** (R5). These carry Content ID and likeness risk for a monetised channel. Use our own reaction shots, stickers or generated art instead.
- Reference footage, music, logos or the exact designs. Learn the technique, then build our own version in Remotion.

## Asset sources (licence-checked 2026-11-30, see the research notes)

Downloaded so far: 56 SFX (Mixkit plus 44 Pixabay) and 12 music tracks (Mixkit). Each project starts its SFX rotation at a different variant (seeded by the project name).


| Source | Use | Notes |
|---|---|---|
| YouTube Audio Library ("Attribution not required") | **Main music source** | Copyright-safe, and YouTube says these tracks won't be Content ID claimed. Download manually in Studio. |
| Mixkit | music and SFX (current) | Free licence, commercial OK |
| Pixabay | SFX freely; music only with a saved licence certificate | Some music is Content ID registered. No scraping. |
| Sonniss GDC bundles | big professional SFX pool | Royalty-free and commercial. Don't redistribute. Huge (GBs), so pick categories. |
| Freesound | **CC0 only**, by hand | API is non-commercial |
| ✗ BBC Sound Effects, Uppbeat or Zapsplat free tiers | avoid | non-commercial, or a credit required in every description |
| Google Fonts (OFL) | Tamil display fonts: Catamaran, Anek Tamil, Mukta Malar, Arima | for the text families above |

Every asset goes in a manifest (`assets/sfx/manifest.json`, `assets/music/manifest.json`) with its source URL and licence.

## Variety rules (apply on every new video)

1. Before planning, read `styles/usage_log.json` (recipes used so far).
2. Pick a **recipe**: 1 hook, 1–2 main layouts plus the format's base layout, 1 card family, 1 text family, 1 transition accent, 1 sound palette, and a music track.
3. The recipe must differ from the **previous video's** in at least 3 of: hook, card family, text family, transition accent, sound palette, music track. **The music track is never the same twice in a row.**
4. Match the recipe to the content: tutorial → calm or premium palettes and phone_demo; news or list → spec cards, grid reveal, countdown; explainer → question titles, circle face, diagram cards.
5. Propose the recipe to the user in one short table, then build it. Afterwards, append it to `styles/usage_log.json`.
6. If a module is still ⬜, either build it first (tell the user the extra time) or choose a ✅ alternative.
