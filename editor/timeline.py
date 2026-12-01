"""timeline.json schema - the single source of truth for a render.

All times are OUTPUT seconds (after cuts) unless a field says `src_`.
Geometry is normalized 0..1 unless it says `_px`.
The Remotion renderer only draws what this file says; all decisions live here.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator

LayoutKind = Literal["talking_head_full", "split_proof", "fullscreen_proof", "proof_with_bubble", "graphic_card",
                     "phone_demo", "topic_split", "intro_card", "end_screen",
                     "spec_card", "grid_reveal", "compare_card", "glass_card", "montage"]
SfxKind = Literal["whoosh", "pop", "click", "ding", "swoosh_up", "impact", "riser", "sweep", "glitch", "shutter",
                  "typing", "notify", "coin", "error", "boing", "scratch", "sparkle", "crowd"]
Transition = Literal["cut", "whip_blur", "slide_up", "zoom_through", "slide_left",
                     "glitch", "smash_zoom", "flash", "bw_flash"]
TitleStyle = Literal["pill", "pop3d", "glow"]
TitleVariant = Literal["default", "success", "warning", "brand"]
Rect = tuple[float, float, float, float]  # x, y, w, h (normalized)


class TimeRange(BaseModel):
    start: float = Field(ge=0)
    end: float

    @model_validator(mode="after")
    def _order(self):
        if self.end <= self.start:
            raise ValueError(f"end ({self.end}) must be > start ({self.start})")
        return self


class Segment(BaseModel):
    """A kept piece of the source, placed on the output timeline."""
    src_start: float
    src_end: float
    out_start: float
    out_end: float
    speed: float = 1.0          # >1 = sped-up demo stretch
    mute: bool = False          # voice muted in this segment (sped-up silence)


class Word(TimeRange):
    text: str
    emphasis: bool = False


class Caption(TimeRange):
    words: list[Word]
    y: float = 0.66            # vertical centre of caption, fraction of height
    x: float = 0.5             # horizontal centre
    w: float = 0.81            # max width (narrow captions may wrap to 2 lines)


class Highlight(BaseModel):
    rect: Rect                  # in asset-normalized coords
    start: float                # output time the box starts drawing
    end: float
    color: str = "#E11D2E"
    label: str | None = None


class Blur(BaseModel):
    """Privacy blur on a video/image asset: rect in asset-normalized coords, times in ASSET seconds."""
    rect: Rect
    start: float = 0.0
    end: float = 1e9
    label: str | None = None


class AssetPiece(BaseModel):
    """One continuous run of a video asset on the output timeline (split at every jump cut)."""
    start: float               # output seconds
    end: float
    asset_in: float            # asset seconds at `start`
    rate: float = 1.0


class LayoutClip(TimeRange):
    layout: LayoutKind
    asset: str | None = None              # project-relative image/video path
    asset_size: tuple[int, int] | None = None
    asset_focus: tuple[float, float] = (0.5, 0.5)   # point kept in view when cropping
    region: Rect | None = None            # canvas rect the asset is clipped to
    asset_rect: Rect | None = None        # canvas rect of the (cover/contain-fitted) asset
    ken_burns: tuple[float, float] = (1.0, 1.0)     # scale from -> to over the clip
    video_crop: Rect | None = None        # source-video crop shown in this layout
    bubble: Rect | None = None            # canvas rect for face bubble (circle inscribed)
    highlights: list[Highlight] = []
    transition_in: Transition = "cut"
    card_bg: str | None = None
    note: str | None = None
    asset_kind: Literal["image", "video"] = "image"
    pieces: list[AssetPiece] = []         # video assets only
    blurs: list[Blur] = []
    panel_title: str | None = None        # full-format split panels / cards
    panel_subtitle: str | None = None
    panel_kicker: str | None = None
    still: str | None = None              # image used where no live video exists (end screen)
    card: dict = {}                       # data for card layouts (spec/grid/compare/glass/montage), see LIBRARY.md
    pip: Rect | None = None               # canvas rect of a small presenter box on card layouts


class Zoom(TimeRange):
    """Scale applied to the main face video (talking_head_full)."""
    scale_from: float = 1.0
    scale_to: float = 1.0
    origin: tuple[float, float] = (0.5, 0.3)   # normalized transform origin
    ease: Literal["cut", "smooth"] = "cut"


class Title(TimeRange):
    primary: str
    secondary: str | None = None
    variant: TitleVariant = "default"
    y: float = 0.16
    style: TitleStyle = "pill"            # pill = red box (default); pop3d = chunky 3D word; glow = neon glow word
    x: float | None = None                # centre x for pop3d/glow (None = style default)


class Sfx(BaseModel):
    t: float
    kind: SfxKind
    gain_db: float = -10.0
    file: str | None = None      # resolved from assets/sfx manifest at render time


class Music(BaseModel):
    file: str | None = None
    gain_db: float = -22.0
    duck_db: float = -8.0
    fade_in: float = 0.3
    fade_out: float = 0.8


class AudioSettings(BaseModel):
    target_lufs: float = -14.0
    true_peak_dbtp: float = -1.5
    highpass_hz: int = 80
    denoise: bool = False
    presence_db: float = 2.0
    compressor_ratio: float = 3.0


class ExportSettings(BaseModel):
    width: int = 1080
    height: int = 1920
    fps: int = 30
    crf: int = 17
    preset: str = "slow"
    audio_bitrate: str = "320k"


class Canvas(BaseModel):
    width: int = 1080
    height: int = 1920
    fps: int = 30


class SourceInfo(BaseModel):
    path: str
    duration: float
    fps: float
    width: int
    height: int
    face: dict | None = None     # {cx, cy, h} medians, normalized


class Timeline(BaseModel):
    version: int = 1
    format: Literal["short", "full"] = "short"
    project: str
    style: str
    canvas: Canvas
    source: SourceInfo
    duration: float
    content_end: float | None = None   # end of programme video (end screen follows)
    segments: list[Segment]
    captions: list[Caption] = []
    layouts: list[LayoutClip] = []
    zooms: list[Zoom] = []
    titles: list[Title] = []
    sfx: list[Sfx] = []
    brand: dict = {}          # channel name/handle/colours/banner for cards (full format)
    grade: dict = {}          # editor.grade.Grade as dict (applied to camera footage only)
    music: Music = Music()
    audio: AudioSettings = AudioSettings()
    export: ExportSettings = ExportSettings()
    report: dict = {}

    @model_validator(mode="after")
    def _check(self):
        # Layouts must tile the whole output without overlaps.
        t = 0.0
        for clip in sorted(self.layouts, key=lambda c: c.start):
            if abs(clip.start - t) > 1e-3:
                raise ValueError(f"Layout gap/overlap at {t:.3f}s (next clip starts {clip.start:.3f}s)")
            t = clip.end
        if self.layouts and abs(t - self.duration) > 1e-3:
            raise ValueError(f"Layouts end at {t:.3f}s but duration is {self.duration:.3f}s")
        return self
