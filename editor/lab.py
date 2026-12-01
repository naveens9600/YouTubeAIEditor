"""Design lab: render stills of new card layouts / transitions / title styles using an existing
project's cut video and assets, without touching that project's timeline.json.

  python -m editor.lab <project> <lab_spec.json> [--scale 0.5]

lab_spec.json: {"clips": [{"dur": 6, "layout": "...", "transition_in": "...", "card": {...}, "pip": true}, ...],
                "titles": [{"start": 1, "end": 3, "primary": "...", "style": "pop3d", "y": 0.3, "x": 0.7}],
                "stills": [3.0, 9.5, ...]}
Clips are laid end to end from t=0; the rest of the video is talking head + the project's end screen.
"""

from __future__ import annotations

import sys
from pathlib import Path

from editor.edit.build import CARD_LAYOUTS, DEFAULT_PIP, _resolve_card
from editor.edit import geometry as geo
from editor.project import Project, read_json, write_json
from editor.render import prepare_cut, remotion_render
from editor.timeline import LayoutClip, Timeline, Title


def run_lab(name: str, spec_path: str, scale: float = 0.5) -> list[Path]:
    proj = Project(name)
    tl = Timeline.model_validate(read_json(proj.dir / "timeline.json"))
    spec = read_json(Path(spec_path))
    plan = read_json(proj.dir / "edit_plan.json")
    face = tl.source.face or {"cx": 0.5, "cy": 0.35, "h": 0.3, "w": 0.17}
    sw, sh, cw, ch = tl.source.width, tl.source.height, tl.canvas.width, tl.canvas.height
    end = next((c for c in tl.layouts if c.layout == "end_screen"), None)
    content_end = tl.content_end or tl.duration
    clips, t = [], 0.0
    for c in spec["clips"]:
        d = float(c["dur"])
        clip = LayoutClip(start=round(t, 3), end=round(t + d, 3), layout=c["layout"],
                          transition_in=c.get("transition_in", "cut"), panel_title=c.get("title"))
        if clip.layout in CARD_LAYOUTS:
            clip.card = _resolve_card(proj, dict(c.get("card", {})), plan)
            if c.get("pip"):
                clip.pip = DEFAULT_PIP if c["pip"] is True else tuple(c["pip"])
                clip.video_crop = geo.face_crop_for_region(face, sw, sh, clip.pip[2] * cw, clip.pip[3] * ch,
                                                           face_frac=0.42, face_y=0.42)
        clips.append(clip)
        t += d
    clips.append(LayoutClip(start=round(t, 3), end=round(content_end, 3), layout="talking_head_full",
                            transition_in=spec.get("after_transition", "cut")))
    if end:
        clips.append(end)
    lab = tl.model_copy(update={"layouts": clips, "captions": [], "zooms": [z for z in tl.zooms if z.start >= t],
                                "titles": [Title(**x) for x in spec.get("titles", [])]})
    Timeline.model_validate(lab.model_dump())   # tiling check
    props = lab.model_dump(mode="json")
    props["video"] = "work/cut.mp4"
    pp = proj.work / "lab" / "lab_props.json"
    pp.parent.mkdir(parents=True, exist_ok=True)
    write_json(pp, props)
    prepare_cut(proj, tl)
    outs = []
    for s in spec["stills"]:
        f = int(round(float(s) * tl.canvas.fps))
        out = proj.work / "lab" / f"lab_{float(s):06.2f}.png"
        remotion_render(proj, pp, out, still_frame=f, scale=scale)
        outs.append(out)
    return outs


if __name__ == "__main__":
    args = sys.argv[1:]
    sc = float(args[args.index("--scale") + 1]) if "--scale" in args else 0.5
    for p in run_lab(args[0], args[1], sc):
        print(p)
