import { AbsoluteFill, useCurrentFrame, useVideoConfig, interpolate, spring, Easing } from "remotion";
import type { LayoutClip, TimelineProps } from "../types";
import { FaceVideo } from "./FaceVideo";
import { ProofImage } from "./ProofImage";
import { COLORS } from "../theme";

const SPLIT_Y = 0.55;

/** Entrance motion for a layout clip (no overlap with the previous clip = hard cut + motion). */
const useEntrance = (kind: LayoutClip["transition_in"]) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  if (kind === "cut") return {};
  const p = spring({ frame, fps, config: { damping: 18, stiffness: 160 }, durationInFrames: 8 });
  if (kind === "slide_up") return { transform: `translateY(${(1 - p) * 30}%)` };
  if (kind === "zoom_through") return { transform: `scale(${1.25 - 0.25 * p})`, filter: `blur(${(1 - p) * 14}px)` };
  // whip_blur: fast horizontal whip with motion blur
  const x = interpolate(frame, [0, 6], [18, 0], { extrapolateRight: "clamp", easing: Easing.out(Easing.cubic) });
  const b = interpolate(frame, [0, 6], [22, 0], { extrapolateRight: "clamp" });
  return { transform: `translateX(${x}%)`, filter: `blur(${b}px)` };
};

const Bubble: React.FC<{ clip: LayoutClip; p: TimelineProps; W: number; H: number }> = ({ clip, p, W, H }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  if (!clip.bubble) return null;
  const [bx, by, bw] = clip.bubble;
  const size = bw * W;
  const pop = spring({ frame: frame - 3, fps, config: { damping: 12, stiffness: 170 } });
  return (
    <div
      style={{
        position: "absolute",
        left: bx * W,
        top: by * H,
        width: size,
        height: size,
        borderRadius: "50%",
        overflow: "hidden",
        border: `8px solid ${COLORS.white}`,
        boxShadow: "0 18px 45px rgba(0,0,0,0.35)",
        transform: `scale(${pop})`,
        background: "#222",
      }}
    >
      <FaceVideo src={p.video} clipStart={clip.start} srcW={p.source.width} srcH={p.source.height}
        boxW={size - 16} boxH={size - 16} crop={clip.video_crop} />
    </div>
  );
};

export const LayoutView: React.FC<{ clip: LayoutClip; p: TimelineProps }> = ({ clip, p }) => {
  const { width: W, height: H } = useVideoConfig();
  const entrance = useEntrance(clip.transition_in);
  const face = (boxW: number, boxH: number, crop?: LayoutClip["video_crop"], zooms = false) => (
    <FaceVideo src={p.video} clipStart={clip.start} srcW={p.source.width} srcH={p.source.height}
      boxW={boxW} boxH={boxH} crop={crop} zooms={zooms ? p.zooms : undefined} />
  );

  let body: React.ReactNode = null;
  switch (clip.layout) {
    case "talking_head_full":
      body = face(W, H, null, true);
      break;
    case "fullscreen_proof":
      body = (
        <>
          <AbsoluteFill style={{ background: COLORS.ink }} />
          <ProofImage clip={clip} W={W} H={H} />
        </>
      );
      break;
    case "split_proof":
      body = (
        <>
          <AbsoluteFill style={{ background: COLORS.ink }} />
          <ProofImage clip={clip} W={W} H={H} />
          <div style={{ position: "absolute", left: 0, top: SPLIT_Y * H, width: W, height: (1 - SPLIT_Y) * H, overflow: "hidden" }}>
            {face(W, (1 - SPLIT_Y) * H, clip.video_crop)}
          </div>
          <div style={{ position: "absolute", left: 0, top: SPLIT_Y * H - 5, width: W, height: 10, background: COLORS.yellow,
            boxShadow: "0 0 18px rgba(255,212,0,0.8)" }} />
        </>
      );
      break;
    case "proof_with_bubble":
      body = (
        <>
          <AbsoluteFill style={{ background: "linear-gradient(160deg, #F4FFF7 0%, #FAF9FA 45%, #FFF8D6 100%)" }} />
          <AbsoluteFill style={{
            backgroundImage: "radial-gradient(rgba(0,0,0,0.07) 2px, transparent 2px)",
            backgroundSize: "36px 36px",
          }} />
          <AbsoluteFill style={{ background: "radial-gradient(circle at 50% 40%, rgba(34,197,94,0.22), transparent 55%)" }} />
          <ProofImage clip={clip} W={W} H={H} rounded />
          <Bubble clip={clip} p={p} W={W} H={H} />
        </>
      );
      break;
    case "graphic_card":
      body = (
        <>
          <AbsoluteFill style={{ background: clip.card_bg ?? COLORS.canvas }} />
          <AbsoluteFill style={{
            backgroundImage: "radial-gradient(rgba(0,0,0,0.08) 2px, transparent 2px)",
            backgroundSize: "36px 36px",
          }} />
          <AbsoluteFill style={{ background: "radial-gradient(circle at 50% 45%, rgba(34,197,94,0.18), transparent 60%)" }} />
          <Bubble clip={clip} p={p} W={W} H={H} />
        </>
      );
      break;
  }
  return <AbsoluteFill style={{ overflow: "hidden", ...entrance }}>{body}</AbsoluteFill>;
};
