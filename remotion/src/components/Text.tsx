import { useCurrentFrame, useVideoConfig, spring, interpolate } from "remotion";
import type { Caption, LayoutKind, Title } from "../types";
import { COLORS, FONT, VARIANT, outline } from "../theme";

/** Big keyword title: blur-pop in, quick fade out. Rendered inside a Sequence starting at title.start. */
export const TitleView: React.FC<{ t: Title; onLight: boolean }> = ({ t, onLight }) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const dur = Math.round((t.end - t.start) * fps);
  const p = spring({ frame, fps, config: { damping: 12, stiffness: 190 } });
  const p2 = spring({ frame: frame - 4, fps, config: { damping: 11, stiffness: 200 } });
  const out = interpolate(frame, [dur - 5, dur], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const blur = interpolate(frame, [0, 6], [16, 0], { extrapolateRight: "clamp" });
  const v = VARIANT[t.variant] ?? VARIANT.default;
  const primaryColor = onLight ? COLORS.ink : v.primary;
  const stroke = onLight ? "" : outline(5);
  // Shrink long lines so each title stays on one line (Tamil glyphs are wide).
  const fit = (s: string, base: number) => Math.round(Math.min(base, (base * 13) / Math.max(13, [...s].length)));
  const size1 = fit(t.primary, 92);
  const size2 = t.secondary ? fit(t.secondary, 104) : 0;
  return (
    <div
      style={{
        position: "absolute",
        left: width * 0.06,
        width: width * 0.81,
        top: t.y * height,
        transform: `translateY(-50%) scale(${0.7 + 0.3 * p})`,
        opacity: out,
        filter: `blur(${blur}px)`,
        textAlign: "center",
        fontFamily: FONT,
        lineHeight: 1.12,
      }}
    >
      <div style={{ fontSize: size1, fontWeight: 900, whiteSpace: "nowrap", color: primaryColor, textShadow: `${stroke}${stroke ? "," : ""} 0 8px 24px rgba(0,0,0,${onLight ? 0.12 : 0.5})` }}>
        {t.primary}
      </div>
      {t.secondary ? (
        <div
          style={{
            fontSize: size2,
            fontWeight: 900,
            whiteSpace: "nowrap",
            color: v.secondary,
            transform: `scale(${p2})`,
            textShadow: `${onLight ? outline(4, "#fff") : outline(5)}, 0 0 28px ${v.glow}, 0 0 60px ${v.glow}`,
          }}
        >
          {t.secondary}
        </div>
      ) : null}
    </div>
  );
};

/** Phrase caption; the word being spoken turns yellow and pops slightly. */
export const CaptionView: React.FC<{ c: Caption; layout: LayoutKind }> = ({ c }) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const t = c.start + frame / fps;
  const pop = spring({ frame, fps, config: { damping: 14, stiffness: 260 }, durationInFrames: 5 });
  return (
    <div
      style={{
        position: "absolute",
        left: (c.x - c.w / 2) * width,
        width: c.w * width,
        top: c.y * height,
        transform: `translateY(-50%) scale(${0.85 + 0.15 * pop})`,
        textAlign: "center",
        fontFamily: FONT,
        fontWeight: 800,
        fontSize: c.w < 0.6 ? 62 : 70,
        lineHeight: 1.2,
        color: COLORS.white,
        textShadow: `${outline(6)}, 0 6px 18px rgba(0,0,0,0.55)`,
      }}
    >
      {c.words.map((w, i) => {
        const active = t >= w.start && t < w.end + 0.05;
        const hot = active || w.emphasis;
        return (
          <span
            key={i}
            style={{
              display: "inline-block",
              margin: "0 10px",
              color: hot ? COLORS.yellow : COLORS.white,
              transform: active ? "scale(1.08)" : "scale(1)",
            }}
          >
            {w.text}
          </span>
        );
      })}
    </div>
  );
};
