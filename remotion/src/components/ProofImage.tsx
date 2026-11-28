import { Img, staticFile, useCurrentFrame, useVideoConfig, interpolate, spring, Easing } from "remotion";
import type { Highlight, LayoutClip } from "../types";

/** Animated highlight box drawn inside the image container (rect is asset-normalized). */
const HighlightBox: React.FC<{ h: Highlight; clipStart: number; w: number; hgt: number }> = ({ h, clipStart, w, hgt }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const local = frame - Math.round((h.start - clipStart) * fps);
  if (local < 0) return null;
  const draw = interpolate(local, [0, 9], [0, 1], { extrapolateRight: "clamp", easing: Easing.out(Easing.cubic) });
  const pop = spring({ frame: local, fps, config: { damping: 11, stiffness: 180 } });
  const [x, y, rw, rh] = h.rect;
  const pad = 10;
  const bw = rw * w + pad * 2;
  const bh = rh * hgt + pad * 2;
  const per = 2 * (bw + bh);
  return (
    <svg
      style={{
        position: "absolute",
        left: x * w - pad,
        top: y * hgt - pad,
        width: bw,
        height: bh,
        overflow: "visible",
        transform: `scale(${0.92 + 0.08 * pop})`,
        filter: `drop-shadow(0 0 12px ${h.color})`,
      }}
    >
      <rect x={4} y={4} width={bw - 8} height={bh - 8} rx={16} fill="rgba(225,29,46,0.08)" stroke={h.color}
        strokeWidth={9} strokeDasharray={per} strokeDashoffset={per * (1 - draw)} strokeLinecap="round" />
    </svg>
  );
};

/** Screenshot placed at clip.asset_rect, clipped to clip.region, with Ken Burns + highlights. */
export const ProofImage: React.FC<{ clip: LayoutClip; W: number; H: number; rounded?: boolean }> = ({ clip, W, H, rounded }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  if (!clip.asset || !clip.asset_rect || !clip.region) return null;
  const [rx, ry, rw, rh] = clip.region;
  const [ax, ay, aw, ah] = clip.asset_rect;
  const dur = (clip.end - clip.start) * fps;
  const kb = interpolate(frame, [0, dur], clip.ken_burns, { extrapolateRight: "clamp" });
  // Push toward the first highlight if any, else the focus point.
  const f = clip.highlights[0]
    ? [clip.highlights[0].rect[0] + clip.highlights[0].rect[2] / 2, clip.highlights[0].rect[1] + clip.highlights[0].rect[3] / 2]
    : clip.asset_focus;
  const iw = aw * W;
  const ih = ah * H;
  return (
    <div style={{ position: "absolute", left: rx * W, top: ry * H, width: rw * W, height: rh * H, overflow: "hidden" }}>
      <div
        style={{
          position: "absolute",
          left: (ax - rx) * W,
          top: (ay - ry) * H,
          width: iw,
          height: ih,
          transform: `scale(${kb})`,
          transformOrigin: `${f[0] * 100}% ${f[1] * 100}%`,
          borderRadius: rounded ? 28 : 0,
          overflow: rounded ? "hidden" : "visible",
          boxShadow: rounded ? "0 24px 60px rgba(0,0,0,0.28)" : undefined,
        }}
      >
        <Img src={staticFile(clip.asset)} style={{ width: "100%", height: "100%", display: "block" }} />
        {clip.highlights.map((h, i) => (
          <HighlightBox key={i} h={h} clipStart={clip.start} w={iw} hgt={ih} />
        ))}
      </div>
    </div>
  );
};
