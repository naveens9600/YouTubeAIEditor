"""Command-line entry point. Subcommands are added phase by phase."""

import shutil
import subprocess
from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

app = typer.Typer(help="yte - AI-assisted YouTube video editor", no_args_is_help=True)
console = Console()


@app.command()
def doctor() -> None:
    """Check that all required tools and libraries are available."""
    table = Table("Component", "Status", "Detail")

    for tool in ("ffmpeg", "ffprobe", "node", "npx"):
        path = shutil.which(tool)
        table.add_row(tool, "[green]ok[/]" if path else "[red]missing[/]", path or "")

    for mod in ("cv2", "scenedetect", "faster_whisper", "librosa", "soundfile",
                "mediapipe", "yt_dlp", "pydantic", "PIL", "numpy"):
        try:
            m = __import__(mod)
            table.add_row(mod, "[green]ok[/]", str(getattr(m, "__version__", "")))
        except Exception as e:  # noqa: BLE001
            table.add_row(mod, "[red]error[/]", str(e)[:60])

    try:
        out = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True).stdout
        for f in ("arnndn", "loudnorm", "sidechaincompress", "subtitles", "zscale"):
            ok = f" {f} " in out
            table.add_row(f"ffmpeg:{f}", "[green]ok[/]" if ok else "[yellow]n/a[/]", "")
    except FileNotFoundError:
        pass

    console.print(table)


@app.command()
def new(
    name: str = typer.Argument(..., help="Project name (folder under projects/)"),
    src: list[Path] = typer.Option(..., "--src", "-s", help="Source video file(s)"),
    broll: list[Path] = typer.Option([], "--broll", "-b", help="B-roll images/videos/audio"),
    language: str = typer.Option("ta", help="Spoken language code (ta, en, ...)"),
    format: str = typer.Option("short", "--format", help="short (9:16 Short) or full (16:9 long video)"),
) -> None:
    """Create a project and copy sources into it (originals are never modified).
    Several --src clips are joined in the given order (e.g. Intro then Main)."""
    from editor.ingest import create_project

    for p in [*src, *broll]:
        if not p.exists():
            raise typer.BadParameter(f"File not found: {p}")
    proj = create_project(name, src, broll)
    cfg = proj.load()
    cfg["language"] = language
    cfg["format"] = format
    cfg["style"] = "tamil-tech-mix" if format == "short" else "tamil-tech-long"
    proj.save(cfg)
    console.print(f"[green]Project ready:[/] {proj.dir}")
    console.print(f"  sources: {cfg['sources']}\n  broll:   {cfg['broll']}")


@app.command()
def analyze(
    name: str = typer.Argument(..., help="Project name"),
    force: bool = typer.Option(False, help="Recompute everything"),
    only: list[str] = typer.Option([], help="Recompute only these stages: audio, transcript, visual, scenes, frames"),
    model: str = typer.Option("large-v3", help="Whisper model: large-v3, medium, small"),
) -> None:
    """Ingest + analyze footage -> work/analysis.json and work/analysis_summary.md."""
    from editor.analyze.pipeline import run_analysis
    from editor.project import Project

    proj = Project(name)
    run_analysis(proj, force=force, only=only or None, model=model)
    console.print(f"\n[bold green]Done.[/] See {proj.work / 'analysis_summary.md'}")


@app.command()
def retranscribe(
    name: str = typer.Argument(..., help="Project name"),
    start: float = typer.Option(..., help="Range start (source seconds)"),
    end: float = typer.Option(..., help="Range end (source seconds)"),
    prompt: str = typer.Option(None, help="Vocabulary hint, e.g. brand/app words the speaker uses"),
    model: str = typer.Option("large-v3", help="Whisper model"),
) -> None:
    """Re-transcribe a bad stretch in short windows and splice it into the transcript."""
    from editor.analyze import transcribe as tr
    from editor.project import Project, read_json, write_json

    proj = Project(name)
    path = proj.work / "analysis" / "transcript.json"
    t = read_json(path)
    backup = path.with_name("transcript.before_retranscribe.json")
    if not backup.exists():
        write_json(backup, t)
    new = tr.transcribe_range(proj.work / "audio_16k.wav", start, end, t.get("language", "ta"), model, prompt)
    keep = [s for s in t["segments"] if s["end"] <= start or s["start"] >= end]
    t["segments"] = sorted(keep + new, key=lambda s: s["start"])
    for i, s in enumerate(t["segments"]):
        s["id"] = i
    t.setdefault("retranscribed", []).append({"start": start, "end": end, "model": model, "prompt": prompt})
    write_json(path, t)
    tr.write_srt(t, proj.work / "transcript.srt")
    tr.write_text(t, proj.work / "transcript.txt")
    console.print(f"[green]✓[/] spliced {len(new)} segments into {path.name} (backup: {backup.name})")


@app.command("blur-audit")
def blur_audit(
    name: str = typer.Argument(..., help="Project name"),
    asset: str = typer.Option(None, help="Asset path as used in edit_plan.json (default: first with blurs)"),
    every: float = typer.Option(1.0, help="Seconds between audit frames"),
    start: float = typer.Option(0.0, help="Asset start time"),
    end: float = typer.Option(1e9, help="Asset end time"),
) -> None:
    """Privacy check: contact sheets of a screen recording with the planned blurs applied."""
    from editor.blur_audit import audit
    from editor.project import Project

    for p in audit(Project(name), asset, every, start, end):
        console.print(f"  {p}")


@app.command()
def ref(
    urls: list[str] = typer.Argument(..., help="YouTube URL(s) to study"),
    force: bool = typer.Option(False, help="Re-analyze even if cached"),
) -> None:
    """Download reference video(s) and extract an editing-style profile."""
    from editor.reference import analyze_reference

    for url in urls:
        p = analyze_reference(url, force=force)
        pc = p["pacing"]
        console.print(
            f"[green]✓[/] {p['source']['id']}: {pc['shots']} shots, {pc['cuts_per_min']} cuts/min, "
            f"avg shot {pc['avg_shot_s']}s | layouts {p['layout_time_share']} | "
            f"{p['audio']['loudness'].get('integrated_lufs')} LUFS, "
            f"{p['audio']['strong_hits_per_min']} hits/min"
        )


@app.command()
def build(name: str = typer.Argument(..., help="Project name")) -> None:
    """Build timeline.json from analysis + edit_plan.json + corrections.json."""
    from editor.edit.build import build as build_timeline
    from editor.project import Project

    proj = Project(name)
    tl = build_timeline(proj)
    r = tl.report
    console.print(f"[green]✓ timeline.json[/] {r['source_duration']:.2f}s → {r['output_duration']:.2f}s, "
                  f"{r['jump_cuts']} cuts, {r['layout_clips']} layouts, max static {r['max_static_s']}s, "
                  f"{r['captions']} captions, {r['titles']} titles, {r['sfx']} sfx")
    for w in r["warnings"]:
        console.print(f"  [yellow]⚠ {w}[/]")
    console.print(f"Report: {proj.work / 'timeline_report.md'}")


@app.command()
def rough(name: str = typer.Argument(..., help="Project name")) -> None:
    """Fast FFmpeg-only preview: cuts + captions + layout labels (no motion graphics)."""
    from editor.edit.preview import rough_cut
    from editor.project import Project

    out = rough_cut(Project(name))
    console.print(f"[green]✓ rough cut[/] {out}")


@app.command()
def render(
    name: str = typer.Argument(..., help="Project name"),
    scale: float = typer.Option(1.0, help="Render scale (0.5 = fast 540x960 draft)"),
    frames: str = typer.Option(None, help="Frame range, e.g. 0-120"),
) -> None:
    """Render the final video (Remotion graphics + FFmpeg audio) to output/<name>_vN.mp4."""
    from editor.project import Project
    from editor.render import render as do_render

    out = do_render(Project(name), scale=scale, frames=frames)
    console.print(f"[bold green]✓ {out}[/]")


@app.command()
def stills(
    name: str = typer.Argument(..., help="Project name"),
    at: list[float] = typer.Option(..., "--at", help="Output times in seconds"),
    scale: float = typer.Option(0.5, help="Still scale"),
) -> None:
    """Render single frames for quick design review."""
    from editor.project import Project
    from editor.render import stills as do_stills

    for p in do_stills(Project(name), at, scale):
        console.print(f"  {p}")


@app.command()
def qc(
    file: Path = typer.Argument(..., help="Video file to check"),
    name: str = typer.Option(None, help="Project name (compares against its timeline)"),
) -> None:
    """Run automatic quality checks on any video file."""
    from editor import qc as qc_mod
    from editor.project import Project, read_json
    from editor.timeline import Timeline

    tl = Timeline.model_validate(read_json(Project(name).dir / "timeline.json")) if name else None
    r = qc_mod.check(file, tl)
    console.print(qc_mod.report_md(r))


@app.command()
def thumbs(name: str = typer.Argument(..., help="Project name")) -> None:
    """Render two 1080x1920 Shorts thumbnails (A: face + big text, B: proof screenshot + face bubble)."""
    from editor.project import Project
    from editor.thumbnail import render_thumbnails

    for p in render_thumbnails(Project(name)):
        console.print(f"[green]✓[/] {p}")


@app.command()
def finalize(
    name: str = typer.Argument(..., help="Project name"),
    version: int = typer.Option(None, "--version", "-v", help="Version to keep (default: latest)"),
    dry_run: bool = typer.Option(False, help="Only show what would happen"),
) -> None:
    """After the user confirms: keep one final output, send other renders to the Recycle Bin."""
    from editor.finalize import finalize as do_finalize, plan_finalize
    from editor.project import Project

    proj = Project(name)
    v, renames, trash = plan_finalize(proj, version)
    console.print(f"Keep v{v} as final: " + ", ".join(d.name for d in renames.values()))
    console.print("Recycle: " + (", ".join(p.name for p in trash) or "nothing"))
    if dry_run:
        return
    final = do_finalize(proj, version)
    console.print(f"[bold green]✓ Final:[/] {final}")


@app.command()
def version() -> None:
    """Print version."""
    from editor import __version__
    console.print(__version__)


if __name__ == "__main__":
    app()
