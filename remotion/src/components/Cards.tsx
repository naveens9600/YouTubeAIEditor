/**
 * Info-card layouts for the 16:9 format (see styles/LIBRARY.md, module family C):
 *   spec_card    light product card: image + title (accent word) + icon spec list + launch/price stamps
 *   grid_reveal  items pop into a grid one by one
 *   compare_card two products side by side with a row-by-row comparison and an optional winner
 *   glass_card   dark purple glass UI: numbered steps, tool row, typed prompt, statement
 *   montage      quick flash-cut shots (cold open) while the voice continues
 * Reveal timing uses card.delay / card.stagger (defaults mirror editor/edit/build.py CARD_DELAY/STAGGER,
 * which places the matching SFX).
 */
import { AbsoluteFill, Img, OffthreadVideo, Sequence, spring, staticFile, useCurrentFrame, useVideoConfig, interpolate, Easing } from "remotion";
import type { LayoutClip, TimelineProps } from "../types";
import { FaceVideo } from "./FaceVideo";
import { COLORS, FONT } from "../theme";

type CardProps = { clip: LayoutClip; p: TimelineProps };

const useReveal = (atSec: number, damping = 14) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  return spring({ frame: frame - Math.round(atSec * fps), fps, config: { damping, stiffness: 170 } });
};

const delayOf = (c: LayoutClip) => Number(c.card.delay ?? 0.4);
const staggerOf = (c: LayoutClip) => Number(c.card.stagger ?? 0.35);

/** Title with one accent word/phrase coloured (card.accent must be a substring of the title). */
const AccentTitle: React.FC<{ text: string; accent?: string; color: string; size: number; ink?: string }> = ({ text, accent, color, size, ink = COLORS.ink }) => {
  const i = accent ? text.indexOf(accent) : -1;
  const parts = i < 0 ? [text] : [text.slice(0, i), accent!, text.slice(i + accent!.length)];
  return (
    <span style={{ fontFamily: FONT, fontWeight: 800, fontSize: size, color: ink, lineHeight: 1.05 }}>
      {parts.map((s, k) => <span key={k} style={{ color: i >= 0 && k === 1 ? color : ink }}>{s}</span>)}
    </span>
  );
};

/** Small line icons (stroke SVG) for spec rows. */
export const Icon: React.FC<{ name?: string; size: number; color: string }> = ({ name = "dot", size, color }) => {
  const s = { fill: "none", stroke: color, strokeWidth: 2, strokeLinecap: "round" as const, strokeLinejoin: "round" as const };
  const paths: Record<string, React.ReactNode> = {
    display: <><rect x="5" y="2" width="14" height="20" rx="3" {...s} /><path d="M10 19h4" {...s} /></>,
    chip: <><rect x="6" y="6" width="12" height="12" rx="2" {...s} /><path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4" {...s} /></>,
    camera: <><rect x="2" y="6" width="20" height="14" rx="3" {...s} /><circle cx="12" cy="13" r="4" {...s} /><path d="M8 6l2-3h4l2 3" {...s} /></>,
    battery: <><rect x="2" y="7" width="17" height="10" rx="2" {...s} /><path d="M22 10v4M5 10v4M8 10v4" {...s} /></>,
    charge: <path d="M13 2L4 14h7l-1 8 9-12h-7z" {...s} />,
    storage: <><ellipse cx="12" cy="5" rx="8" ry="3" {...s} /><path d="M4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3" {...s} /></>,
    os: <><rect x="4" y="9" width="16" height="11" rx="3" {...s} /><path d="M8 9a4 4 0 018 0M8 5L7 3M16 5l1-2" {...s} /></>,
    star: <path d="M12 2l3 6.5 7 1-5 5 1.2 7L12 18l-6.2 3.5L7 14.5l-5-5 7-1z" {...s} />,
    price: <><path d="M3 12V3h9l9 9-9 9z" {...s} /><circle cx="8" cy="8" r="1.6" {...s} /></>,
    calendar: <><rect x="3" y="5" width="18" height="16" rx="2" {...s} /><path d="M3 10h18M8 3v4M16 3v4" {...s} /></>,
    check: <path d="M4 12l5 5L20 6" {...s} />,
    cross: <path d="M6 6l12 12M18 6L6 18" {...s} />,
    speaker: <><path d="M4 9h4l5-4v14l-5-4H4z" {...s} /><path d="M17 8a5 5 0 010 8M19.5 5.5a9 9 0 010 13" {...s} /></>,
    dot: <circle cx="12" cy="12" r="4" {...s} />,
  };
  return <svg width={size} height={size} viewBox="0 0 24 24">{paths[name] ?? paths.dot}</svg>;
};

/** Presenter in a rounded box (optional on every card). */
const Pip: React.FC<CardProps & { dark?: boolean }> = ({ clip, p, dark }) => {
  const { width: W, height: H } = useVideoConfig();
  const pop = useReveal(0.15);
  if (!clip.pip) return null;
  const [x, y, w, h] = clip.pip;
  return (
    <div style={{ position: "absolute", left: x * W, top: y * H, width: w * W, height: h * H, borderRadius: 28, overflow: "hidden",
      border: `6px solid ${dark ? "rgba(255,255,255,0.85)" : "#fff"}`, boxShadow: "0 24px 60px rgba(0,0,0,0.35)",
      transform: `scale(${0.8 + 0.2 * pop})`, opacity: pop, transformOrigin: "bottom right" }}>
      <FaceVideo src={p.video} clipStart={clip.start} srcW={p.source.width} srcH={p.source.height}
        boxW={w * W - 12} boxH={h * H - 12} crop={clip.video_crop} />
    </div>
  );
};

// ------------------------------------------------------------------ spec_card
const SpecCard: React.FC<CardProps> = ({ clip, p }) => {
  const { width: W, height: H } = useVideoConfig();
  const c = clip.card;
  const accent = c.color ?? p.brand?.primary ?? COLORS.red;
  const d = delayOf(clip), st = staggerOf(clip);
  const specs: { icon?: string; text: string }[] = c.specs ?? [];
  const stamps: { label: string; value: string }[] = c.stamps ?? [];
  const titleIn = useReveal(0.05);
  const boxIn = useReveal(0.15, 12);
  const stampIn = useReveal(d + (specs.length + 1) * st, 10);
  return (
    <>
      <AbsoluteFill style={{ background: "linear-gradient(135deg, #F7F4EC 0%, #F1F3F7 100%)" }} />
      <div style={{ position: "absolute", right: -W * 0.08, top: -H * 0.25, width: W * 0.5, height: W * 0.5, borderRadius: "50%",
        border: `2px solid ${accent}22` }} />
      <div style={{ position: "absolute", left: -W * 0.1, bottom: -H * 0.4, width: W * 0.45, height: W * 0.45, borderRadius: "50%",
        border: `2px solid ${accent}1A` }} />
      <div style={{ position: "absolute", top: H * 0.07, width: W, textAlign: "center", opacity: titleIn,
        transform: `translateY(${(1 - titleIn) * -24}px)` }}>
        {c.kicker ? <div style={{ fontFamily: FONT, fontWeight: 700, fontSize: 26, letterSpacing: 6, color: "#7A7F8C", marginBottom: 6 }}>
          {String(c.kicker).toUpperCase()}</div> : null}
        <AccentTitle text={c.title ?? clip.panel_title ?? ""} accent={c.accent} color={accent} size={84} />
        <div style={{ width: 120, height: 4, background: accent, borderRadius: 4, margin: "14px auto 0" }} />
      </div>
      {/* product box */}
      <div style={{ position: "absolute", left: W * 0.12, top: H * 0.27, width: W * 0.26, height: H * 0.6, background: "#fff",
        borderRadius: 34, boxShadow: "0 30px 80px rgba(30,35,60,0.16)", display: "flex", alignItems: "center", justifyContent: "center",
        transform: `scale(${0.85 + 0.15 * boxIn})`, opacity: boxIn }}>
        {c.image ? <Img src={staticFile(c.image)} style={{ maxWidth: "82%", maxHeight: "86%", objectFit: "contain",
          filter: "drop-shadow(0 18px 24px rgba(0,0,0,0.22))" }} /> : null}
      </div>
      {/* stamps */}
      <div style={{ position: "absolute", left: W * 0.03, top: H * 0.58, display: "flex", flexDirection: "column", gap: 18,
        transform: `rotate(-5deg) scale(${0.6 + 0.4 * stampIn})`, opacity: stampIn, transformOrigin: "left center" }}>
        {stamps.map((s, i) => (
          <div key={i} style={{ background: "#fff", border: `3px solid ${accent}`, borderRadius: 14, padding: "10px 18px",
            fontFamily: FONT, boxShadow: "0 10px 26px rgba(0,0,0,0.12)" }}>
            <div style={{ fontWeight: 700, fontSize: 18, letterSpacing: 2, color: "#7A7F8C" }}>{s.label.toUpperCase()}</div>
            <div style={{ fontWeight: 900, fontSize: 34, color: COLORS.ink }}>{s.value}</div>
          </div>
        ))}
      </div>
      {/* spec rows */}
      <div style={{ position: "absolute", left: W * 0.45, top: H * 0.29, width: clip.pip ? W * 0.29 : W * 0.48,
        display: "flex", flexDirection: "column", gap: H * 0.022 }}>
        {specs.map((s, i) => <SpecRow key={i} s={s} at={d + i * st} accent={accent} />)}
      </div>
      <Pip clip={clip} p={p} />
    </>
  );
};

const SpecRow: React.FC<{ s: { icon?: string; text: string }; at: number; accent: string }> = ({ s, at, accent }) => {
  const r = useReveal(at);
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 22, opacity: r, transform: `translateX(${(1 - r) * 60}px)` }}>
      <div style={{ flex: "0 0 64px", height: 64, borderRadius: 18, background: `${accent}14`, display: "flex",
        alignItems: "center", justifyContent: "center" }}><Icon name={s.icon} size={36} color={accent} /></div>
      <div style={{ fontFamily: FONT, fontWeight: 700, fontSize: 38, color: "#1E2230", lineHeight: 1.15 }}>{s.text}</div>
    </div>
  );
};

// ---------------------------------------------------------------- grid_reveal
const GridReveal: React.FC<CardProps> = ({ clip, p }) => {
  const { width: W, height: H } = useVideoConfig();
  const c = clip.card;
  const accent = c.color ?? p.brand?.primary ?? COLORS.red;
  const items: { image?: string; label?: string; sub?: string }[] = c.items ?? [];
  const cols = Number(c.cols ?? Math.min(5, Math.max(2, Math.ceil(items.length / 2))));
  const rows = Math.ceil(items.length / cols);
  const gap = W * 0.018;
  const areaW = W * 0.86, areaH = H * 0.66;
  const tw = Math.min((areaW - gap * (cols - 1)) / cols, ((areaH - gap * (rows - 1)) / rows) * 0.8);
  const th = tw * 1.25;
  const titleIn = useReveal(0.05);
  return (
    <>
      <AbsoluteFill style={{ background: "linear-gradient(160deg, #F6F7F2 0%, #EDF1EA 100%)" }} />
      <div style={{ position: "absolute", top: H * 0.06, width: W, textAlign: "center", opacity: titleIn }}>
        {c.kicker ? <div style={{ fontFamily: FONT, fontWeight: 700, fontSize: 26, letterSpacing: 6, color: accent }}>
          {String(c.kicker).toUpperCase()}</div> : null}
        <AccentTitle text={c.title ?? clip.panel_title ?? ""} accent={c.accent} color={accent} size={72} />
      </div>
      <div style={{ position: "absolute", left: (W - (cols * tw + (cols - 1) * gap)) / 2,
        top: H * 0.24 + (areaH - (rows * th + (rows - 1) * gap)) / 2,
        display: "grid", gridTemplateColumns: `repeat(${cols}, ${tw}px)`, gap }}>
        {items.map((it, i) => <GridTile key={i} it={it} at={delayOf(clip) + i * staggerOf(clip)} w={tw} h={th} />)}
      </div>
      <Pip clip={clip} p={p} />
    </>
  );
};

const GridTile: React.FC<{ it: { image?: string; label?: string; sub?: string }; at: number; w: number; h: number }> = ({ it, at, w, h }) => {
  const r = useReveal(at, 11);
  return (
    <div style={{ width: w, height: h, background: "#fff", borderRadius: 24, boxShadow: "0 16px 40px rgba(30,40,30,0.12)",
      display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "space-between", padding: "8% 6%",
      boxSizing: "border-box", transform: `scale(${0.4 + 0.6 * r})`, opacity: Math.min(1, r * 1.4) }}>
      {it.image ? <Img src={staticFile(it.image)} style={{ width: "100%", height: "72%", objectFit: "contain" }} /> : <div />}
      <div style={{ textAlign: "center", fontFamily: FONT }}>
        <div style={{ fontWeight: 800, fontSize: Math.max(18, w * 0.085), color: COLORS.ink }}>{it.label}</div>
        {it.sub ? <div style={{ fontWeight: 600, fontSize: Math.max(14, w * 0.065), color: "#7A7F8C" }}>{it.sub}</div> : null}
      </div>
    </div>
  );
};

// -------------------------------------------------------------- compare_card
const CompareCard: React.FC<CardProps> = ({ clip, p }) => {
  const { width: W, height: H } = useVideoConfig();
  const c = clip.card;
  const accent = c.color ?? p.brand?.primary ?? COLORS.red;
  const d = delayOf(clip), st = staggerOf(clip);
  const rows: [string, string, string, ("a" | "b" | null)?][] = c.rows ?? [];
  const A = c.a ?? {}, B = c.b ?? {};
  const titleIn = useReveal(0.05);
  const aIn = useReveal(0.2, 12), bIn = useReveal(0.35, 12);
  const winIn = useReveal(d + 1.2 + rows.length * st + 0.2, 9);
  const tile = (it: any, r: number, side: "a" | "b") => (
    <div style={{ width: W * 0.25, height: H * 0.4, background: "#fff", borderRadius: 26, position: "relative",
      boxShadow: "0 20px 50px rgba(30,35,60,0.14)", display: "flex", flexDirection: "column", alignItems: "center",
      justifyContent: "center", transform: `translateY(${(1 - r) * 60}px)`, opacity: r,
      outline: c.winner === side ? `${6 * winIn}px solid ${accent}` : "none" }}>
      {it.image ? <Img src={staticFile(it.image)} style={{ height: "62%", maxWidth: "80%", objectFit: "contain" }} /> : null}
      <div style={{ fontFamily: FONT, fontWeight: 800, fontSize: 36, color: COLORS.ink, marginTop: 10 }}>{it.name}</div>
      {it.sub ? <div style={{ fontFamily: FONT, fontWeight: 600, fontSize: 24, color: "#7A7F8C" }}>{it.sub}</div> : null}
      {c.winner === side ? <div style={{ position: "absolute", top: -22, background: accent, color: "#fff", fontFamily: FONT,
        fontWeight: 900, fontSize: 24, letterSpacing: 2, padding: "6px 18px", borderRadius: 999, transform: `scale(${winIn})` }}>
        {c.winner_label ?? "WINNER"}</div> : null}
    </div>
  );
  return (
    <>
      <AbsoluteFill style={{ background: "linear-gradient(135deg, #F7F4EC 0%, #F1F3F7 100%)" }} />
      <div style={{ position: "absolute", top: H * 0.05, width: W, textAlign: "center", opacity: titleIn }}>
        {c.kicker ? <div style={{ fontFamily: FONT, fontWeight: 700, fontSize: 26, letterSpacing: 6, color: "#7A7F8C" }}>
          {String(c.kicker).toUpperCase()}</div> : null}
        <AccentTitle text={c.title ?? clip.panel_title ?? ""} accent={c.accent} color={accent} size={76} />
      </div>
      <div style={{ position: "absolute", left: W * 0.17, top: H * 0.2 }}>{tile(A, aIn, "a")}</div>
      <div style={{ position: "absolute", right: W * 0.17, top: H * 0.2 }}>{tile(B, bIn, "b")}</div>
      <div style={{ position: "absolute", left: W * 0.44, top: H * 0.33, width: W * 0.12, textAlign: "center", fontFamily: FONT,
        fontWeight: 900, fontSize: 96, fontStyle: "italic", color: accent, opacity: aIn, textShadow: "0 10px 30px rgba(0,0,0,0.15)" }}>VS</div>
      <div style={{ position: "absolute", left: W * 0.17, top: H * 0.66, width: W * 0.66, display: "flex", flexDirection: "column", gap: 12 }}>
        {rows.map((r, i) => <CompareRow key={i} r={r} at={d + 1.2 + i * st} accent={accent} />)}
      </div>
    </>
  );
};

const CompareRow: React.FC<{ r: [string, string, string, ("a" | "b" | null)?]; at: number; accent: string }> = ({ r, at, accent }) => {
  const k = useReveal(at);
  const [label, a, b, win] = r;
  const cell = (v: string, on: boolean, align: "right" | "left") => (
    <div style={{ flex: 1, textAlign: align, fontWeight: on ? 900 : 700, fontSize: 30, color: on ? accent : "#1E2230" }}>{v}</div>
  );
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 14, fontFamily: FONT, background: "rgba(255,255,255,0.85)",
      borderRadius: 16, padding: "12px 18px", opacity: k, transform: `scale(${0.9 + 0.1 * k})`, boxShadow: "0 6px 16px rgba(0,0,0,0.06)" }}>
      {cell(a, win === "a", "right")}
      <div style={{ flex: "0 0 34%", textAlign: "center", fontWeight: 700, fontSize: 20, letterSpacing: 2, color: "#7A7F8C" }}>{label.toUpperCase()}</div>
      {cell(b, win === "b", "left")}
    </div>
  );
};

// ---------------------------------------------------------------- glass_card
const GLASS = { bg: "#0B0618", panel: "rgba(255,255,255,0.06)", edge: "rgba(190,150,255,0.28)", text: "#EDE7FF", dim: "#A99BD6", glow: "#8B5CF6" };

const GlassPanel: React.FC<{ style?: React.CSSProperties; children?: React.ReactNode }> = ({ style, children }) => (
  <div style={{ background: GLASS.panel, border: `1.5px solid ${GLASS.edge}`, borderRadius: 26, backdropFilter: "blur(14px)",
    boxShadow: "0 30px 80px rgba(0,0,0,0.45), inset 0 1px 0 rgba(255,255,255,0.12)", ...style }}>{children}</div>
);

const GlassCard: React.FC<CardProps> = ({ clip, p }) => {
  const { width: W, height: H } = useVideoConfig();
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const c = clip.card;
  const glow = c.color ?? GLASS.glow;
  const d = delayOf(clip), st = staggerOf(clip);
  const variant: string = c.variant ?? "steps";
  const items: any[] = c.items ?? [];
  const head = useReveal(0.05);
  const orb = 0.85 + 0.15 * Math.sin((frame / fps) * Math.PI * 1.2);
  let body: React.ReactNode = null;

  if (variant === "steps") {
    const n = items.length;
    const cw = Math.min(W * 0.15, (W * 0.8) / Math.max(1, n) - 24);
    body = (
      <div style={{ position: "absolute", top: H * 0.34, width: W, display: "flex", justifyContent: "center", gap: 26 }}>
        {items.map((it, i) => <GlassChip key={i} n={i + 1} it={it} at={d + i * st} w={cw} active={c.active === i + 1}
          glow={glow} lift={Math.sin((i / Math.max(1, n - 1)) * Math.PI) * -H * 0.05} />)}
      </div>
    );
  } else if (variant === "tools") {
    body = (
      <div style={{ position: "absolute", top: H * 0.3, width: W, display: "flex", justifyContent: "center", alignItems: "center", gap: 34 }}>
        {items.map((it, i) => <ToolTile key={i} it={it} at={d + i * st} big={c.active === i + 1} glow={glow} />)}
      </div>
    );
  } else if (variant === "prompt") {
    const text: string = c.text ?? "";
    const cps = Number(c.cps ?? 38);   // characters per second
    const shown = Math.max(0, Math.floor((frame / fps - d - 0.3) * cps));
    const caret = Math.floor((frame / fps) * 2) % 2 === 0;
    body = (
      <>
        <div style={{ position: "absolute", left: W * 0.07, top: H * 0.36, width: W * 0.32, fontFamily: FONT, opacity: head }}>
          <div style={{ fontWeight: 900, fontSize: 84, lineHeight: 1.0, color: "#fff", textShadow: `0 0 30px ${glow}` }}>{c.label ?? clip.panel_title}</div>
          <div style={{ width: 140, height: 6, background: glow, borderRadius: 6, marginTop: 22, boxShadow: `0 0 18px ${glow}` }} />
        </div>
        <GlassPanel style={{ position: "absolute", left: W * 0.44, top: H * 0.2, width: W * 0.48, minHeight: H * 0.5, padding: "34px 40px",
          boxSizing: "border-box", opacity: head, transform: `translateY(${(1 - head) * 40}px)` }}>
          <div style={{ fontFamily: FONT, fontWeight: 700, fontSize: 22, letterSpacing: 4, color: GLASS.dim, marginBottom: 18 }}>
            ● {String(c.header ?? "THE PROMPT").toUpperCase()}</div>
          <div style={{ fontFamily: FONT, fontWeight: 600, fontSize: 36, lineHeight: 1.45, color: GLASS.text, whiteSpace: "pre-wrap" }}>
            {text.slice(0, shown)}<span style={{ opacity: caret ? 1 : 0, color: glow }}>▍</span>
          </div>
        </GlassPanel>
      </>
    );
  } else {   // statement: big label + bullet panel, vertically centred
    body = (
      <AbsoluteFill style={{ display: "flex", flexDirection: "row", alignItems: "center", padding: `0 ${W * 0.07}px`, gap: W * 0.05 }}>
        <div style={{ flex: "0 0 34%", fontFamily: FONT, opacity: head }}>
          <div style={{ fontWeight: 900, fontSize: 80, lineHeight: 1.0, color: "#fff", textShadow: `0 0 30px ${glow}` }}>{c.label ?? clip.panel_title}</div>
          <div style={{ width: 140, height: 6, background: glow, borderRadius: 6, marginTop: 22, boxShadow: `0 0 18px ${glow}` }} />
        </div>
        <GlassPanel style={{ flex: 1, padding: "30px 38px", boxSizing: "border-box" }}>
          {items.map((it, i) => <GlassBullet key={i} it={it} at={d + i * st} glow={glow} />)}
        </GlassPanel>
      </AbsoluteFill>
    );
  }
  return (
    <>
      <AbsoluteFill style={{ background: GLASS.bg }} />
      <AbsoluteFill style={{ background: `radial-gradient(circle at 20% 10%, ${glow}40, transparent 45%), radial-gradient(circle at 85% 90%, #3B82F633, transparent 40%)` }} />
      <AbsoluteFill style={{ backgroundImage: "linear-gradient(rgba(255,255,255,0.035) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.035) 1px, transparent 1px)",
        backgroundSize: "64px 64px" }} />
      {c.title && variant !== "prompt" && variant !== "statement" ? (
        <div style={{ position: "absolute", top: H * 0.09, width: W, textAlign: "center", fontFamily: FONT, opacity: head }}>
          {c.kicker ? <div style={{ fontWeight: 700, fontSize: 24, letterSpacing: 6, color: GLASS.dim }}>{String(c.kicker).toUpperCase()}</div> : null}
          <div style={{ fontWeight: 900, fontSize: 70, color: "#fff", textShadow: `0 0 26px ${glow}88` }}>{c.title}</div>
        </div>
      ) : null}
      {variant === "steps" || variant === "tools" ? (
        <div style={{ position: "absolute", left: W / 2 - 60, top: H * 0.8, width: 120, height: 120, borderRadius: "50%",
          background: `radial-gradient(circle at 35% 30%, #fff, ${glow} 45%, #2E1065 100%)`, boxShadow: `0 0 ${70 * orb}px ${glow}`,
          transform: `scale(${orb})`, opacity: head }} />
      ) : null}
      {body}
      <Pip clip={clip} p={p} dark />
    </>
  );
};

const GlassChip: React.FC<{ n: number; it: any; at: number; w: number; active: boolean; glow: string; lift: number }> = ({ n, it, at, w, active, glow, lift }) => {
  const r = useReveal(at, 12);
  const label = typeof it === "string" ? it : it.label;
  const sub = typeof it === "string" ? null : it.sub;
  return (
    <GlassPanel style={{ width: w, padding: "26px 16px", boxSizing: "border-box", textAlign: "center",
      transform: `translateY(${lift + (1 - r) * 50}px) scale(${active ? 1.08 : 1})`, opacity: r,
      borderColor: active ? glow : GLASS.edge, boxShadow: active ? `0 0 40px ${glow}88, inset 0 1px 0 rgba(255,255,255,0.15)` : undefined }}>
      <div style={{ fontFamily: FONT, fontWeight: 900, fontSize: 58, color: active ? "#fff" : GLASS.text }}>{String(n).padStart(2, "0")}</div>
      <div style={{ fontFamily: FONT, fontWeight: 700, fontSize: 24, color: GLASS.text, marginTop: 6 }}>{label}</div>
      {sub ? <div style={{ fontFamily: FONT, fontWeight: 500, fontSize: 18, color: GLASS.dim, marginTop: 4 }}>{sub}</div> : null}
    </GlassPanel>
  );
};

const ToolTile: React.FC<{ it: any; at: number; big: boolean; glow: string }> = ({ it, at, big, glow }) => {
  const r = useReveal(at, 12);
  const s = big ? 300 : 230;
  return (
    <GlassPanel style={{ width: s, height: s, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center",
      gap: 18, transform: `scale(${0.6 + 0.4 * r})`, opacity: r, borderColor: big ? glow : GLASS.edge,
      boxShadow: big ? `0 0 50px ${glow}77` : undefined }}>
      {it.logo ? <Img src={staticFile(it.logo)} style={{ width: s * 0.42, height: s * 0.42, objectFit: "contain" }} />
        : <Icon name={it.icon ?? "star"} size={s * 0.36} color={big ? "#fff" : GLASS.text} />}
      <div style={{ fontFamily: FONT, fontWeight: 700, fontSize: big ? 32 : 26, color: big ? "#fff" : GLASS.dim }}>{it.label}</div>
    </GlassPanel>
  );
};

const GlassBullet: React.FC<{ it: any; at: number; glow: string }> = ({ it, at, glow }) => {
  const r = useReveal(at);
  const label = typeof it === "string" ? it : it.label;
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 18, padding: "14px 0", opacity: r, transform: `translateX(${(1 - r) * 40}px)` }}>
      <div style={{ width: 16, height: 16, borderRadius: "50%", background: glow, boxShadow: `0 0 14px ${glow}` }} />
      <div style={{ fontFamily: FONT, fontWeight: 700, fontSize: 36, color: GLASS.text }}>{label}</div>
    </div>
  );
};

// -------------------------------------------------------------------- montage
const Montage: React.FC<CardProps> = ({ clip }) => {
  const { width: W, height: H, fps } = useVideoConfig();
  const frame = useCurrentFrame();
  const c = clip.card;
  const shots: any[] = c.shots ?? [];
  let t = 0;
  const seqs = shots.map((s, i) => {
    const from = Math.round(t * fps);
    const dur = Math.max(1, Math.round(Number(s.dur ?? 0.8) * fps));
    t += Number(s.dur ?? 0.8);
    const bw = s.bw ?? c.bw ?? true;
    const style: React.CSSProperties = { width: W, height: H, objectFit: "cover",
      filter: bw ? "grayscale(1) contrast(1.25) brightness(1.05)" : "saturate(1.15) contrast(1.1)" };
    return (
      <Sequence key={i} from={from} durationInFrames={dur}>
        <AbsoluteFill style={{ transform: `scale(${1.04 + 0.06 * (frame - from) / dur})` }}>
          {s.kind === "video" ? <OffthreadVideo src={staticFile(s.asset)} trimBefore={Math.round(Number(s.asset_in ?? 0) * fps)} muted style={style} />
            : s.asset ? <Img src={staticFile(s.asset)} style={style} /> : null}
        </AbsoluteFill>
        {s.text ? <div style={{ position: "absolute", bottom: H * 0.12, width: W, textAlign: "center", fontFamily: FONT, fontWeight: 900,
          fontSize: 92, color: "#fff", textShadow: "0 6px 0 #000, 0 0 30px rgba(0,0,0,0.6)", fontStyle: "italic" }}>{s.text}</div> : null}
        {c.flash ?? true ? <AbsoluteFill style={{ background: "#fff",
          opacity: interpolate(frame - from, [0, 3], [i === 0 ? 0 : 0.9, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }) }} /> : null}
      </Sequence>
    );
  });
  return (
    <>
      <AbsoluteFill style={{ background: "#000" }} />
      {seqs}
      <AbsoluteFill style={{ boxShadow: "inset 0 0 220px rgba(0,0,0,0.75)" }} />
    </>
  );
};

export const CardView: React.FC<CardProps> = ({ clip, p }) => {
  switch (clip.layout) {
    case "spec_card": return <SpecCard clip={clip} p={p} />;
    case "grid_reveal": return <GridReveal clip={clip} p={p} />;
    case "compare_card": return <CompareCard clip={clip} p={p} />;
    case "glass_card": return <GlassCard clip={clip} p={p} />;
    case "montage": return <Montage clip={clip} p={p} />;
    default: return null;
  }
};

export const CARD_LAYOUTS = new Set(["spec_card", "grid_reveal", "compare_card", "glass_card", "montage"]);
export const _easing = Easing;
