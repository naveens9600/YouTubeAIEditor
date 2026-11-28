import { loadFont as loadTamil } from "@remotion/google-fonts/NotoSansTamil";
import { loadFont as loadPoppins } from "@remotion/google-fonts/Poppins";

const tamil = loadTamil("normal", { weights: ["700", "800", "900"], subsets: ["tamil", "latin"] });
const poppins = loadPoppins("normal", { weights: ["700", "800", "900"], subsets: ["latin"] });

// Latin glyphs from Poppins, Tamil glyphs fall through to Noto Sans Tamil.
export const FONT = `${poppins.fontFamily}, ${tamil.fontFamily}, sans-serif`;

export const COLORS = {
  yellow: "#FFD400",
  green: "#22C55E",
  red: "#E11D2E",
  cyan: "#22D3EE",
  white: "#FFFFFF",
  canvas: "#FAF9FA",
  ink: "#0B0B0F",
};

export const VARIANT: Record<string, { primary: string; secondary: string; glow: string }> = {
  default: { primary: COLORS.white, secondary: COLORS.yellow, glow: "rgba(255,212,0,0.55)" },
  brand: { primary: COLORS.white, secondary: COLORS.green, glow: "rgba(34,197,94,0.6)" },
  success: { primary: COLORS.white, secondary: COLORS.green, glow: "rgba(34,197,94,0.7)" },
  warning: { primary: COLORS.white, secondary: COLORS.red, glow: "rgba(225,29,46,0.7)" },
};

// Heavy outline that stays crisp at any size (8-direction text-shadow + soft drop).
export const outline = (px: number, color = "#000") => {
  const s: string[] = [];
  for (let a = 0; a < 16; a++) {
    const r = (a / 16) * Math.PI * 2;
    s.push(`${(Math.cos(r) * px).toFixed(1)}px ${(Math.sin(r) * px).toFixed(1)}px 0 ${color}`);
  }
  return s.join(", ");
};
