import { OffthreadVideo, staticFile, useCurrentFrame, useVideoConfig, interpolate, Easing } from "remotion";
import type { Rect, Zoom } from "../types";

/**
 * The cut video (already in output time). `clipStart` is the layout clip's start in seconds,
 * because this component lives inside a <Sequence> whose local frame 0 == clipStart.
 * - crop: normalized source rect to show, fitted to fill the box (box = parent size)
 * - zooms: talking-head punch-ins (absolute output times)
 */
export const FaceVideo: React.FC<{
  src: string;
  clipStart: number;
  srcW: number;
  srcH: number;
  boxW: number;
  boxH: number;
  crop?: Rect | null;
  zooms?: Zoom[];
}> = ({ src, clipStart, srcW, srcH, boxW, boxH, crop, zooms }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = clipStart + frame / fps;

  const [cx, cy, cw, ch] = crop ?? [0, 0, 1, 1];
  const scale = Math.max(boxW / (cw * srcW), boxH / (ch * srcH));
  const vw = srcW * scale;
  const vh = srcH * scale;
  const left = -cx * srcW * scale + (boxW - cw * srcW * scale) / 2;
  const top = -cy * srcH * scale + (boxH - ch * srcH * scale) / 2;

  let z = 1;
  let origin: [number, number] = [0.5, 0.5];
  const zm = zooms?.find((q) => t >= q.start && t < q.end);
  if (zm) {
    origin = zm.origin;
    z =
      zm.ease === "smooth"
        ? interpolate(t, [zm.start, zm.end], [zm.scale_from, zm.scale_to], {
            easing: Easing.inOut(Easing.quad),
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
          })
        : zm.scale_from;
  }

  return (
    <div style={{ position: "absolute", inset: 0, overflow: "hidden" }}>
      <div
        style={{
          position: "absolute",
          inset: 0,
          transform: `scale(${z})`,
          transformOrigin: `${origin[0] * 100}% ${origin[1] * 100}%`,
        }}
      >
        <OffthreadVideo
          src={staticFile(src)}
          trimBefore={Math.round(clipStart * fps)}
          muted
          style={{ position: "absolute", left, top, width: vw, height: vh, maxWidth: "none" }}
        />
      </div>
    </div>
  );
};
