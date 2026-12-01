// Mirrors editor/timeline.py (pydantic). Times in output seconds, rects normalized [x, y, w, h].
export type Rect = [number, number, number, number];

export type Word = { start: number; end: number; text: string; emphasis: boolean };
export type Caption = { start: number; end: number; words: Word[]; y: number; x: number; w: number };
export type Highlight = { rect: Rect; start: number; end: number; color: string; label?: string | null };

export type LayoutKind =
  | "talking_head_full"
  | "split_proof"
  | "fullscreen_proof"
  | "proof_with_bubble"
  | "graphic_card"
  | "phone_demo"
  | "topic_split"
  | "intro_card"
  | "end_screen"
  | "spec_card"
  | "grid_reveal"
  | "compare_card"
  | "glass_card"
  | "montage";

export type Transition = "cut" | "whip_blur" | "slide_up" | "zoom_through" | "slide_left"
  | "glitch" | "smash_zoom" | "flash" | "bw_flash";

export type Blur = { rect: Rect; start: number; end: number; label?: string | null };
export type AssetPiece = { start: number; end: number; asset_in: number; rate: number };

export type LayoutClip = {
  start: number;
  end: number;
  layout: LayoutKind;
  asset?: string | null;
  asset_size?: [number, number] | null;
  asset_focus: [number, number];
  region?: Rect | null;
  asset_rect?: Rect | null;
  ken_burns: [number, number];
  video_crop?: Rect | null;
  bubble?: Rect | null;
  highlights: Highlight[];
  transition_in: Transition;
  card_bg?: string | null;
  note?: string | null;
  asset_kind: "image" | "video";
  pieces: AssetPiece[];
  blurs: Blur[];
  panel_title?: string | null;
  panel_subtitle?: string | null;
  panel_kicker?: string | null;
  still?: string | null;
  card: Record<string, any>;
  pip?: Rect | null;
};

export type Zoom = {
  start: number;
  end: number;
  scale_from: number;
  scale_to: number;
  origin: [number, number];
  ease: "cut" | "smooth";
};

export type Title = {
  start: number;
  end: number;
  primary: string;
  secondary?: string | null;
  variant: "default" | "success" | "warning" | "brand";
  y: number;
  style?: "pill" | "pop3d" | "glow";
  x?: number | null;
};

export type TimelineProps = {
  format?: "short" | "full";
  content_end?: number | null;
  brand?: { channel?: string | null; handle?: string | null; banner?: string | null; primary?: string; glow?: string };
  project: string;
  style: string;
  canvas: { width: number; height: number; fps: number };
  source: { width: number; height: number; face?: { cx: number; cy: number; h: number; w: number } | null };
  duration: number;
  video: string; // public-dir relative path of the cut video (output time)
  captions: Caption[];
  layouts: LayoutClip[];
  zooms: Zoom[];
  titles: Title[];
};
