"""Finalize a project after the user confirms a version.

Keeps exactly one deliverable set in output/:
  <name>_final.mp4, <name>_final.ta.srt, <name>_final.qc.md/.qc.json, <name>_final.edit.json
  <name>_thumb_*.jpg (thumbnails are kept)
Every other render (old versions, rough cut, their sidecars) goes to the Windows
Recycle Bin, so it can still be restored.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

from editor.media import console
from editor.project import Project


def recycle(path: Path) -> None:
    """Send a file to the Recycle Bin (recoverable), never a hard delete."""
    import os

    # -Command ignores extra args, so pass the path via the environment (also safe for spaces/quotes).
    ps = ("Add-Type -AssemblyName Microsoft.VisualBasic; "
          "[Microsoft.VisualBasic.FileIO.FileSystem]::DeleteFile($env:YTE_RECYCLE_PATH, "
          "'OnlyErrorDialogs', 'SendToRecycleBin')")
    env = {**os.environ, "YTE_RECYCLE_PATH": str(path.resolve())}
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
                       capture_output=True, text=True, env=env)
    if r.returncode != 0 or path.exists():
        raise RuntimeError(f"Could not recycle {path.name}: {r.stderr.strip()[-400:]}")


def plan_finalize(proj: Project, version: int | None = None) -> tuple[int, dict[Path, Path], list[Path]]:
    out = proj.output
    versions = sorted(int(m.group(1)) for p in out.glob(f"{proj.name}_v*.mp4")
                      if (m := re.fullmatch(rf"{re.escape(proj.name)}_v(\d+)\.mp4", p.name)))
    if not versions:
        raise FileNotFoundError("No rendered versions found")
    v = version or versions[-1]
    if v not in versions:
        raise ValueError(f"v{v} not found (have {versions})")
    keep_stem = f"{proj.name}_v{v}"
    renames = {p: out / p.name.replace(keep_stem, f"{proj.name}_final", 1)
               for p in out.glob(f"{keep_stem}.*")}
    keep = set(renames) | set(out.glob(f"{proj.name}_thumb_*")) | set(out.glob(f"{proj.name}_final*"))
    trash = [p for p in out.iterdir() if p.is_file() and p not in keep]
    return v, renames, trash


def finalize(proj: Project, version: int | None = None) -> Path:
    v, renames, trash = plan_finalize(proj, version)
    for p in trash:
        recycle(p)
        console.print(f"  [dim]recycled[/] {p.name}")
    final = None
    for src, dst in renames.items():
        if dst.exists():
            recycle(dst)
        src.rename(dst)
        if dst.suffix == ".mp4":
            final = dst
        console.print(f"  [green]kept[/] {dst.name}")
    return final
