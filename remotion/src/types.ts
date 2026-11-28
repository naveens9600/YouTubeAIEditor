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
  | "graphic_card";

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
  transition_in: "cut" | "whip_blur" | "slide_up" | "zoom_through";
  card_bg?: string | null;
  note?: string | null;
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
};

export type TimelineProps = {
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
