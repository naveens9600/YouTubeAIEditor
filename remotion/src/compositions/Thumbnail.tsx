import { AbsoluteFill, Img, staticFile } from "remotion";
import { COLORS, FONT, outline } from "../theme";

export type ThumbProps = {
  variant: "face" | "proof";
  face: string;
  srcW: number;
  srcH: number;
  faceBox: { cx: number; cy: number; h: number };
  kicker: string;
  line1: string;
  line2: string;
  badge?: string | null;
  accent: string;
  proof?: string | null;
  proofSize?: [number, number] | null;
  blur: [number, number, number, number][];
};

const W = 1080;
const H = 1920;

const fit = (s: string, base: number, chars: number) =>
  Math.round(Math.min(base, (base * chars) / Math.max(chars, [...s].length)));

/** Face image cropped so the face lands at (fx, fy) of a box with face height `fh` (fraction of box). */
const FaceCrop: React.FC<{ p: ThumbProps; boxW: number; boxH: number; fx: number; fy: number; fh: number }> = ({ p, boxW, boxH, fx, fy, fh }) => {
  const scale = (fh * boxH) / (p.faceBox.h * p.srcH);
  const w = p.srcW * scale;
  const h = p.srcH * scale;
  let left = fx * boxW - p.faceBox.cx * w;
  let top = fy * boxH - p.faceBox.cy * h;
  left = Math.min(0, Math.max(boxW - w, left));
  top = Math.min(0, Math.max(boxH - h, top));
  return <Img src={staticFile(p.face)} style={{ position: "absolute", left, top, width: w, height: h, maxWidth: "none" }} />;
};

const Badge: React.FC<{ text: string; color: string }> = ({ text, color }) => (
  <div style={{ display: "inline-block", padding: "14px 34px", borderRadius: 999, background: color, color: COLORS.ink,
    fontFamily: FONT, fontWeight: 900, fontSize: 52, boxShadow: "0 10px 30px rgba(0,0,0,0.35)" }}>{text}</div>
);

/** A: speaker full-bleed, big hook text over the chest. */
const FaceStyle: React.FC<ThumbProps> = (p) => (
  <AbsoluteFill style={{ background: "#000" }}>
    <AbsoluteFill style={{ filter: "contrast(1.08) saturate(1.15)" }}>
      <FaceCrop p={p} boxW={W} boxH={H} fx={0.5} fy={0.25} fh={0.26} />
    </AbsoluteFill>
    <AbsoluteFill style={{ background: "linear-gradient(180deg, rgba(0,0,0,0.55) 0%, rgba(0,0,0,0) 22%, rgba(0,0,0,0) 40%, rgba(0,0,0,0.75) 62%, rgba(0,0,0,0.9) 100%)" }} />
    <AbsoluteFill style={{ boxShadow: `inset 0 0 0 14px ${p.accent}` }} />
    {/* brand chip */}
    <div style={{ position: "absolute", top: 70, left: 0, width: W, textAlign: "center" }}>
      <span style={{ fontFamily: FONT, fontWeight: 900, fontSize: fit(p.kicker, 78, 16), color: COLORS.white, padding: "10px 30px",
        background: "rgba(0,0,0,0.55)", borderRadius: 20, border: `4px solid ${p.accent}` }}>{p.kicker}</span>
    </div>
    <div style={{ position: "absolute", top: H * 0.5, left: 0, width: W, textAlign: "center", fontFamily: FONT, lineHeight: 0.98 }}>
      <div style={{ fontSize: fit(p.line1, 230, 7), fontWeight: 900, color: COLORS.yellow,
        textShadow: `${outline(10)}, 0 0 40px rgba(255,212,0,0.55)`, transform: "rotate(-3deg)" }}>{p.line1}</div>
      <div style={{ fontSize: fit(p.line2, 300, 5), fontWeight: 900, color: p.accent,
        textShadow: `${outline(12)}, 0 0 60px ${p.accent}`, transform: "rotate(-3deg)", marginTop: 6 }}>{p.line2}</div>
      {p.badge ? <div style={{ marginTop: 40 }}><Badge text={p.badge} color={COLORS.white} /></div> : null}
    </div>
  </AbsoluteFill>
);

/** B: bright card, tilted proof screenshot, face bubble. */
const ProofStyle: React.FC<ThumbProps> = (p) => {
  const pw = 760;
  const ph = Math.min(1000, p.proofSize ? (pw * p.proofSize[1]) / p.proofSize[0] : 900);
  const top = 230;
  const bubble = 380;
  const bubbleTop = top + ph - bubble * 0.7;        // overlaps the screenshot's bottom-left corner
  const textTop = bubbleTop + bubble + 30;
  return (
    <AbsoluteFill style={{ background: "linear-gradient(160deg, #EFFFF4 0%, #FFFFFF 45%, #FFF6CC 100%)", fontFamily: FONT }}>
      <AbsoluteFill style={{ backgroundImage: "radial-gradient(rgba(0,0,0,0.07) 3px, transparent 3px)", backgroundSize: "44px 44px" }} />
      <AbsoluteFill style={{ background: `radial-gradient(circle at 50% 46%, ${p.accent}44, transparent 50%)` }} />
      <div style={{ position: "absolute", top: 80, width: W, textAlign: "center" }}>
        <div style={{ fontSize: fit(p.kicker, 96, 14), fontWeight: 900, color: COLORS.ink }}>{p.kicker}</div>
      </div>
      {p.proof ? (
        <div style={{ position: "absolute", left: (W - pw) / 2 + 50, top, width: pw, height: ph, transform: "rotate(4deg)",
          borderRadius: 34, overflow: "hidden", boxShadow: "0 40px 90px rgba(0,0,0,0.35)", border: "8px solid #fff" }}>
          <Img src={staticFile(p.proof)} style={{ width: "100%", height: "100%", display: "block" }} />
          {p.blur.map((r, i) => (
            <div key={i} style={{ position: "absolute", left: `${r[0] * 100}%`, top: `${r[1] * 100}%`, width: `${r[2] * 100}%`,
              height: `${r[3] * 100}%`, backdropFilter: "blur(14px)", background: "rgba(20,40,25,0.35)", borderRadius: 12 }} />
          ))}
        </div>
      ) : null}
      <div style={{ position: "absolute", top: textTop, width: W, textAlign: "center", lineHeight: 0.95 }}>
        <div style={{ fontSize: fit(`${p.line1} ${p.line2}`, 170, 10), fontWeight: 900, color: COLORS.ink }}>
          {p.line1} <span style={{ color: p.accent, textShadow: `${outline(5, "#fff")}, 0 0 40px ${p.accent}` }}>{p.line2}</span>
        </div>
        {p.badge ? <div style={{ marginTop: 30 }}><Badge text={p.badge} color={COLORS.yellow} /></div> : null}
      </div>
      <div style={{ position: "absolute", left: 30, top: bubbleTop, width: bubble, height: bubble, borderRadius: "50%",
        overflow: "hidden", border: "12px solid #fff", boxShadow: "0 24px 60px rgba(0,0,0,0.35)" }}>
        <FaceCrop p={p} boxW={bubble - 24} boxH={bubble - 24} fx={0.5} fy={0.45} fh={0.5} />
      </div>
    </AbsoluteFill>
  );
};

export const Thumbnail: React.FC<ThumbProps> = (p) => (p.variant === "proof" ? <ProofStyle {...p} /> : <FaceStyle {...p} />);
