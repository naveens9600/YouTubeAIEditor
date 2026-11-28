import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { loadFont } from "@remotion/google-fonts/NotoSansTamil";

const { fontFamily } = loadFont();

// Smoke-test composition: verifies rendering + Tamil font shaping.
export const HelloShort: React.FC<{ title: string }> = ({ title }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const scale = spring({ frame, fps, config: { damping: 12 } });
  const opacity = interpolate(frame, [0, 10], [0, 1], { extrapolateRight: "clamp" });

  return (
    <AbsoluteFill style={{ backgroundColor: "#111", justifyContent: "center", alignItems: "center" }}>
      <div
        style={{
          fontFamily,
          fontWeight: 800,
          fontSize: 96,
          color: "#fff",
          textAlign: "center",
          transform: `scale(${scale})`,
          opacity,
          padding: 40,
        }}
      >
        {title}
      </div>
    </AbsoluteFill>
  );
};
