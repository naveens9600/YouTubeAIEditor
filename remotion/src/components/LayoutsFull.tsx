import { AbsoluteFill, Img, OffthreadVideo, Sequence, spring, staticFile, useCurrentFrame, useVideoConfig, interpolate, Easing } from "remotion";
import type { Caption, LayoutClip, TimelineProps, Title } from "../types";
import { FaceVideo } from "./FaceVideo";
import { COLORS, FONT, outline } from "../theme";

const PANEL_W = 0.56;

const useEntrance = (kind: LayoutClip["transition_in"]) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  if (kind === "cut") return {};
  const p = spring({ frame, fps, config: { damping: 20, stiffness: 150 }, durationInFrames: 9 });
  if (kind === "slide_left") return { transform: `translateX(${(1 - p) * 12}%)`, opacity: 0.4 + 0.6 * p };
  const b = interpolate(frame, [0, 6], [18, 0], { extrapolateRight: "clamp" });
  return { transform: `translateX(${(1 - p) * 10}%)`, filter: `blur(${b}px)` };
};

/** Screen recording pieces (synced to the talk) with privacy blurs; lives inside the clip's Sequence. */
const ScreenVideo: React.FC<{ clip: LayoutClip; w: number; h: number }> = ({ clip, w, h }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = clip.start + frame / fps;
  const piece = clip.pieces.find((q) => t >= q.start && t < q.end);
  const assetT = piece ? piece.asset_in + (t - piece.start) * piece.rate : -1;
  return (
    <div style={{ position: "absolute", inset: 0, overflow: "hidden", background: "#000" }}>
      {clip.pieces.map((q, i) => (
        <Sequence key={i} from={Math.round((q.start - clip.start) * fps)} durationInFrames={Math.max(1, Math.round((q.end - q.start) * fps))}>
          <OffthreadVideo src={staticFile(clip.asset!)} trimBefore={Math.round(q.asset_in * fps)} playbackRate={q.rate} muted
            style={{ width: w, height: h, objectFit: "cover" }} />
        </Sequence>
      ))}
      {clip.blurs.filter((b) => assetT >= b.start && assetT < b.end).map((b, i) => (
        <div key={`b${i}`} style={{ position: "absolute", left: b.rect[0] * w, top: b.rect[1] * h, width: b.rect[2] * w,
          height: b.rect[3] * h, backdropFilter: "blur(22px) saturate(0.6)", background: "rgba(225,228,232,0.72)", borderRadius: 10 }} />
      ))}
    </div>
  );
};

const Phone: React.FC<{ clip: LayoutClip; height: number }> = ({ clip, height }) => {
  const [aw, ah] = clip.asset_size ?? [720, 1600];
  const sh = height;
  const sw = (sh * aw) / ah;
  const bezel = 16;
  return (
    <div style={{ position: "relative", width: sw + bezel * 2, height: sh + bezel * 2, borderRadius: 54, background: "#111",
      boxShadow: "0 30px 70px rgba(0,0,0,0.35), inset 0 0 0 3px #333", padding: bezel }}>
      <div style={{ position: "relative", width: sw, height: sh, borderRadius: 40, overflow: "hidden", background: "#000" }}>
        {clip.asset_kind === "video" ? <ScreenVideo clip={clip} w={sw} h={sh} /> :
          <Img src={staticFile(clip.asset!)} style={{ width: sw, height: sh, objectFit: "cover" }} />}
      </div>
    </div>
  );
};

const PanelText: React.FC<{ clip: LayoutClip; W: number }> = ({ clip, W }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const p = spring({ frame: frame - 3, fps, config: { damping: 14, stiffness: 170 } });
  const title = clip.panel_title ?? "";
  const size = Math.round(Math.min(92, (92 * 14) / Math.max(14, [...title].length)));
  return (
    <div style={{ fontFamily: FONT, transform: `translateY(${(1 - p) * 30}px)`, opacity: p, maxWidth: W * PANEL_W * 0.42 }}>
      {clip.panel_kicker ? (
        <div style={{ display: "inline-block", background: COLORS.red, color: "#fff", fontWeight: 800, fontSize: 30,
          padding: "6px 18px", borderRadius: 8, marginBottom: 18, letterSpacing: 1 }}>{clip.panel_kicker}</div>
      ) : null}
      <div style={{ fontWeight: 900, fontSize: size, lineHeight: 1.02, color: COLORS.ink }}>{title}</div>
      {clip.panel_subtitle ? (
        <div style={{ fontWeight: 800, fontSize: 40, lineHeight: 1.15, color: COLORS.red, marginTop: 18 }}>{clip.panel_subtitle}</div>
      ) : null}
    </div>
  );
};

export const LayoutFullView: React.FC<{ clip: LayoutClip; p: TimelineProps }> = ({ clip, p }) => {
  const { width: W, height: H } = useVideoConfig();
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const entrance = useEntrance(clip.transition_in);
  const face = (bw: number, bh: number, zooms = false) => (
    <FaceVideo src={p.video} clipStart={clip.start} srcW={p.source.width} srcH={p.source.height}
      boxW={bw} boxH={bh} crop={clip.video_crop} zooms={zooms ? p.zooms : undefined} />
  );

  const brandC = p.brand?.primary ?? COLORS.red;
  const brandGlow = p.brand?.glow ?? "rgba(225,29,46,0.6)";
  let body: React.ReactNode = null;
  switch (clip.layout) {
    case "talking_head_full":
      body = face(W, H, true);
      break;

    case "phone_demo":
    case "topic_split": {
      const pw = W * PANEL_W;
      body = (
        <>
          <AbsoluteFill style={{ background: "#fff" }} />
          <div style={{ position: "absolute", left: 0, top: 0, width: pw, height: H,
            background: "linear-gradient(135deg, #FFFFFF 0%, #FFF5F5 60%, #FFE9EA 100%)" }} />
          <div style={{ position: "absolute", left: 0, top: 0, width: pw, height: H,
            backgroundImage: "radial-gradient(rgba(0,0,0,0.06) 2px, transparent 2px)", backgroundSize: "34px 34px" }} />
          <div style={{ position: "absolute", left: W * 0.045, top: H * 0.16, width: pw * 0.44 }}>
            <PanelText clip={clip} W={W} />
          </div>
          <div style={{ position: "absolute", right: W - pw + W * 0.03, top: H * 0.06 }}>
            {clip.asset ? <Phone clip={clip} height={H * 0.80} /> : null}
          </div>
          <div style={{ position: "absolute", left: pw, top: 0, width: W - pw, height: H, overflow: "hidden" }}>
            {face(W - pw, H)}
          </div>
          <div style={{ position: "absolute", left: pw - 5, top: 0, width: 10, height: H, background: COLORS.red,
            boxShadow: "0 0 18px rgba(225,29,46,0.6)" }} />
        </>
      );
      break;
    }

    case "intro_card": {
      const fw = W * 0.42;
      const fh = H * 0.62;
      const pop = spring({ frame, fps, config: { damping: 13, stiffness: 140 } });
      const slide = interpolate(frame, [0, 12], [60, 0], { extrapolateRight: "clamp", easing: Easing.out(Easing.cubic) });
      const title = clip.panel_title ?? "";
      body = (
        <>
          <AbsoluteFill style={{ background: "#FFFFFF" }} />
          <div style={{ position: "absolute", left: -W * 0.1, top: H * 0.58, width: W * 1.3, height: H * 0.62,
            background: "#080307", transform: "rotate(-6deg)", boxShadow: `0 -10px 0 ${brandC}, 0 -10px 40px ${brandGlow}` }} />
          <div style={{ position: "absolute", left: W * 0.06, top: H * 0.18, fontFamily: FONT, transform: `translateX(${-slide}px)`, opacity: pop }}>
            {clip.panel_kicker ? <div style={{ display: "inline-block", fontWeight: 900, fontSize: 38, color: "#fff", background: "#080307",
              padding: "8px 22px", borderRadius: 10, letterSpacing: 2, border: `3px solid ${brandC}`, boxShadow: `0 0 22px ${brandGlow}`,
              marginBottom: 16 }}>{clip.panel_kicker}</div> : null}
            <div style={{ fontWeight: 900, fontSize: Math.min(170, (170 * 10) / Math.max(10, [...title].length)), lineHeight: 0.95, color: COLORS.ink }}>{title}</div>
            {clip.panel_subtitle ? <div style={{ fontWeight: 800, fontSize: 52, color: COLORS.ink, marginTop: 20, maxWidth: W * 0.45 }}>{clip.panel_subtitle}</div> : null}
          </div>
          <div style={{ position: "absolute", left: W * 0.53, top: H * 0.17, width: fw, height: fh, transform: `rotate(-4deg) scale(${0.85 + 0.15 * pop})`,
            border: "14px solid #fff", borderRadius: 18, overflow: "hidden", boxShadow: "0 30px 70px rgba(0,0,0,0.35)", background: "#222" }}>
            {face(fw - 28, fh - 28)}
          </div>
        </>
      );
      break;
    }

    case "end_screen": {
      const bannerH = p.brand?.banner ? (W * 282) / 1707 : 0;
      const slotW = W * 0.28;   // two stacked 16:9 slots must fit under the banner
      const slotH = (slotW * 9) / 16;
      const pulse = 1 + 0.03 * Math.sin((frame / fps) * Math.PI * 2);
      const top = bannerH + H * 0.06;
      body = (
        <>
          <AbsoluteFill style={{ background: "#080307" }} />
          <AbsoluteFill style={{ backgroundImage: "radial-gradient(rgba(255,255,255,0.10) 1.5px, transparent 1.5px)", backgroundSize: "56px 56px" }} />
          <AbsoluteFill style={{ background: `radial-gradient(circle at 25% 75%, ${brandGlow.replace("0.6", "0.18")}, transparent 45%)` }} />
          {p.brand?.banner ? (
            <Img src={staticFile(p.brand.banner)} style={{ position: "absolute", left: 0, top: 0, width: W, height: bannerH }} />
          ) : clip.still ? (
            <div style={{ position: "absolute", left: W * 0.24 - H * 0.21, top: H * 0.14, width: H * 0.42, height: H * 0.42, borderRadius: "50%", overflow: "hidden",
              border: `10px solid ${brandC}`, boxShadow: `0 0 40px ${brandGlow}` }}>
              <Img src={staticFile(clip.still)} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
            </div>
          ) : null}
          <div style={{ position: "absolute", left: W * 0.05, top: top + H * 0.12, width: W * 0.40, textAlign: "center", fontFamily: FONT }}>
            {!p.brand?.banner && clip.panel_kicker ? <div style={{ color: "#fff", fontWeight: 900, fontSize: 56, marginBottom: 18 }}>{clip.panel_kicker}</div> : null}
            <div style={{ display: "inline-block", background: brandC, color: "#fff", fontWeight: 900, fontSize: 64, padding: "16px 54px",
              borderRadius: 999, transform: `scale(${pulse})`, boxShadow: `0 0 40px ${brandGlow}` }}>{clip.panel_title ?? "Subscribe"}</div>
            {clip.panel_subtitle ? <div style={{ color: "#fff", fontWeight: 700, fontSize: 40, marginTop: 24 }}>{clip.panel_subtitle}</div> : null}
          </div>
          {[0, 1].map((i) => (
            <div key={i} style={{ position: "absolute", left: W * (0.50 + i * 0.0), top: top + i * (slotH + H * 0.04), width: slotW, height: slotH,
              transform: `translateX(${i * slotW * 0.0}px)`, marginLeft: i === 0 ? 0 : 0,
              border: `4px dashed ${brandGlow}`, borderRadius: 16, display: "flex", alignItems: "center", justifyContent: "center",
              color: "rgba(255,255,255,0.5)", fontFamily: FONT, fontWeight: 800, fontSize: 34 }}>Watch next</div>
          ))}
        </>
      );
      break;
    }

    default:
      body = face(W, H, true);
  }
  return <AbsoluteFill style={{ overflow: "hidden", ...entrance }}>{body}</AbsoluteFill>;
};

/** Bottom subtitles: up to 2 lines on a dark box; the spoken word turns yellow. */
export const SubtitleView: React.FC<{ c: Caption }> = ({ c }) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const t = c.start + frame / fps;
  return (
    <div style={{ position: "absolute", left: (c.x - c.w / 2) * width, width: c.w * width, top: c.y * height,
      transform: "translateY(-50%)", textAlign: "center" }}>
      <span style={{ display: "inline", fontFamily: FONT, fontWeight: 700, fontSize: 46, lineHeight: 1.45, color: COLORS.white,
        background: "rgba(0,0,0,0.62)", padding: "4px 14px", borderRadius: 8, boxDecorationBreak: "clone",
        WebkitBoxDecorationBreak: "clone" }}>
        {c.words.map((w, i) => {
          const active = t >= w.start && t < w.end + 0.05;
          return <span key={i} style={{ color: active || w.emphasis ? COLORS.yellow : COLORS.white }}>{w.text}{i < c.words.length - 1 ? " " : ""}</span>;
        })}
      </span>
    </div>
  );
};

/** Full-format keyword title: red pill + secondary line, top-right (presenter sits left of centre). */
export const TitleFullView: React.FC<{ t: Title }> = ({ t }) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const dur = Math.round((t.end - t.start) * fps);
  const p = spring({ frame, fps, config: { damping: 13, stiffness: 180 } });
  const out = interpolate(frame, [dur - 6, dur], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const bg = t.variant === "success" ? COLORS.green : t.variant === "warning" ? COLORS.red : COLORS.ink;
  return (
    <div style={{ position: "absolute", right: width * 0.05, top: t.y * height, textAlign: "right", fontFamily: FONT,
      transform: `translateX(${(1 - p) * 80}px)`, opacity: out }}>
      <div style={{ display: "inline-block", background: bg, color: "#fff", fontWeight: 900, fontSize: 64, padding: "10px 28px",
        borderRadius: 14, boxShadow: "0 12px 30px rgba(0,0,0,0.35)" }}>{t.primary}</div>
      {t.secondary ? (
        <div style={{ marginTop: 12 }}>
          <span style={{ display: "inline-block", background: COLORS.yellow, color: COLORS.ink, fontWeight: 900, fontSize: 48,
            padding: "6px 22px", borderRadius: 12, textShadow: "none" }}>{t.secondary}</span>
        </div>
      ) : null}
    </div>
  );
};

export const _unused = outline;
