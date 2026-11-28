import { AbsoluteFill, Sequence, useVideoConfig } from "remotion";
import type { TimelineProps } from "../types";
import { LayoutView } from "../components/Layouts";
import { CaptionView, TitleView } from "../components/Text";

const LIGHT_LAYOUTS = new Set(["graphic_card", "proof_with_bubble"]);

export const Short: React.FC<TimelineProps> = (p) => {
  const { fps } = useVideoConfig();
  const f = (s: number) => Math.round(s * fps);
  const layoutAt = (t: number) => p.layouts.find((c) => t >= c.start && t < c.end) ?? p.layouts[p.layouts.length - 1];

  return (
    <AbsoluteFill style={{ background: "#000" }}>
      {p.layouts.map((clip, i) => (
        <Sequence key={`l${i}`} from={f(clip.start)} durationInFrames={Math.max(1, f(clip.end) - f(clip.start))} name={`${clip.layout}`}>
          <LayoutView clip={clip} p={p} />
        </Sequence>
      ))}
      {p.titles.map((t, i) => (
        <Sequence key={`t${i}`} from={f(t.start)} durationInFrames={Math.max(1, f(t.end) - f(t.start))} name={`title ${t.primary}`}>
          <TitleView t={t} onLight={LIGHT_LAYOUTS.has(layoutAt(t.start + 0.01).layout) && t.y > 0.3} />
        </Sequence>
      ))}
      {p.captions.map((c, i) => (
        <Sequence key={`c${i}`} from={f(c.start)} durationInFrames={Math.max(1, f(c.end) - f(c.start))} name="caption">
          <CaptionView c={c} layout={layoutAt(c.start + 0.01).layout} />
        </Sequence>
      ))}
    </AbsoluteFill>
  );
};
