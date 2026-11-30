"""Shorts thumbnails (1080x1920) in two styles, rendered as Remotion stills.

  A "face"  : speaker frame full-bleed, darkened edges, huge 3-line hook text over the chest.
  B "proof" : bright card, tilted proof screenshot, big hook text, large face bubble.

Text comes from edit_plan.json "thumbnail" (or falls back to the hook title).
The best face frame is chosen automatically (sharpest, largest face, not at the edges).
"""

from __future__ import annotations

import cv2
import numpy as np

from editor.media import console, run
from editor.project import Project, read_json, write_json


def best_face_frame(proj: Project, n_candidates: int = 8) -> tuple[str, float]:
    """Extract full-res candidates around strong samples; return (project-relative png, time)."""
    vis = read_json(proj.work / "analysis" / "visual.json")["samples"]
    dur = read_json(proj.work / "media.json")["duration"]
    src = proj.dir / read_json(proj.work / "media.json")["source"]
    cand = [s for s in vis if "face" in s and 1.0 < s["t"] < dur - 1.0]
    cand.sort(key=lambda s: s["sharpness"] * s["face"]["h"] / (1 + s["motion"]), reverse=True)
    out_dir = proj.work / "thumb"
    out_dir.mkdir(parents=True, exist_ok=True)
    cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    best, best_score = None, -1.0
    for i, s in enumerate(cand[:n_candidates]):
        p = out_dir / f"cand_{i}.png"
        run(["ffmpeg", "-y", "-ss", f"{s['t']:.3f}", "-i", str(src), "-frames:v", "1",
             "-vf", "scale=in_range=auto:out_range=pc,format=rgb24", str(p)])
        img = cv2.imread(str(p))
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        faces = cascade.detectMultiScale(gray, 1.1, 6, minSize=(150, 150))
        if not len(faces):
            continue
        x, y, w, h = max(faces, key=lambda f: f[2] * f[3])
        face = gray[y:y + h, x:x + w]
        sharp = cv2.Laplacian(face, cv2.CV_64F).var()
        eyes = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_eye.xml").detectMultiScale(
            face[: h // 2], 1.1, 6, minSize=(w // 10, w // 10))
        score = sharp * (1.6 if len(eyes) >= 2 else 1.0)   # prefer open eyes
        if score > best_score:
            best, best_score = (p, s["t"]), score
    if best is None:
        raise RuntimeError("No usable face frame found")
    final = out_dir / "face.png"
    final.write_bytes(best[0].read_bytes())
    return str(final.relative_to(proj.dir)).replace("\\", "/"), best[1]


def thumbnail_props(proj: Project) -> dict:
    tl = read_json(proj.dir / "timeline.json")
    plan = read_json(proj.dir / "edit_plan.json") if (proj.dir / "edit_plan.json").exists() else {}
    th = plan.get("thumbnail", {})
    hook = tl["titles"][0] if tl["titles"] else {"primary": proj.name, "secondary": None}
    face_path, t = best_face_frame(proj)
    proof = next((c for c in tl["layouts"] if c.get("asset") and c["layout"] == "proof_with_bubble"), None) \
        or next((c for c in tl["layouts"] if c.get("asset")), None)
    face = tl["source"]["face"]
    out = {
        "face": face_path,
        "faceTime": t,
        "srcW": tl["source"]["width"], "srcH": tl["source"]["height"],
        "faceBox": {"cx": face["cx"], "cy": face["cy"], "h": face["h"]},
        "kicker": th.get("kicker", hook["primary"]),
        "line1": th.get("line1", (hook.get("secondary") or "").split(" ")[0] if hook.get("secondary") else hook["primary"]),
        "line2": th.get("line2", " ".join((hook.get("secondary") or "").split(" ")[1:])),
        "badge": th.get("badge"),
        "accent": th.get("accent", "#22C55E"),
        "proof": th.get("proof", proof["asset"] if proof else None),
        "proofSize": proof.get("asset_size") if proof else None,
        "blur": th.get("blur", [h["rect"] for h in (proof or {}).get("highlights", [])[:1]]),
    }
    if tl.get("format") == "full":
        out["W"], out["H"] = 1280, 720
        # Proof = a frame of the screen recording (personal-data blurs active at that moment).
        vid = next((c for c in tl["layouts"] if c.get("asset_kind") == "video"), None)
        pt = th.get("proof_time")
        if vid and pt is not None:
            png = proj.work / "thumb" / "proof.png"
            run(["ffmpeg", "-y", "-ss", f"{pt}", "-i", str(proj.dir / vid["asset"]), "-frames:v", "1", str(png)])
            out["proof"] = png.relative_to(proj.dir).as_posix()
            out["proofSize"] = vid["asset_size"]
            out["blur"] = [b["rect"] for b in vid.get("blurs", []) if b["start"] <= pt < b["end"]] + th.get("blur", [])
    return out


def render_thumbnails(proj: Project) -> list:
    from editor.render import REMOTION
    import shutil
    import subprocess

    props = thumbnail_props(proj)
    outs = []
    wide = "W" in props
    for variant in ("face", "proof"):
        p = dict(props, variant=f"{variant}_wide" if wide else variant)
        pf = proj.work / "thumb" / f"props_{variant}.json"
        write_json(pf, p)
        out = proj.output / f"{proj.name}_thumb_{'A' if variant == 'face' else 'B'}_{variant}.jpg"
        console.print(f"[cyan]Thumbnail {variant}[/] → {out.name}")
        args = [shutil.which("npx") or "npx", "remotion", "still", "src/index.ts", "Thumbnail", str(out),
                f"--props={pf}", f"--public-dir={proj.dir}", "--image-format=jpeg", "--jpeg-quality=92",
                "--log=error"]
        r = subprocess.run(args, cwd=REMOTION, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode != 0:
            raise RuntimeError(r.stdout[-2000:] + r.stderr[-2000:])
        outs.append(out)
    return outs
