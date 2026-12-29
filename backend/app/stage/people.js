// People: real proportions, real joints. Feet stay where they step, hands reach what they hold.
import { Builder, RAD, T, V, clamp, lerp, rnd, smooth } from "./kit.js";

const SKINS = ["#e0a987", "#c98d66", "#d59c77", "#b87b55", "#e6b896"];
const BASE = { skin: 2, hair: "#2a1c14", cut: "short", top: "#2f7fd1", low: "#2f3b52", shoe: "#2b2b30", h: 1, w: 1 };
const L = (o) => ({ ...BASE, ...o });
const KID = { h: 0.72, head: 1.32, kid: 1 };
export const FOLK = {
  "🧒": L({ ...KID, top: "#f28b2c", low: "#345", skin: 0 }), "👦": L({ ...KID, h: 0.8, head: 1.22, top: "#e0483e", low: "#33496b" }), "👧": L({ ...KID, h: 0.78, head: 1.24, top: "#e85c93", low: "#6a4fa0", cut: "tails", skirt: 0.36, skin: 4 }),
  "👶": L({ h: 0.5, head: 1.75, kid: 1, top: "#ffd76a", low: "#ffd76a", cut: "tuft", skin: 4, shoe: "#fff" }), "👨": L({ top: "#2c7a7b", low: "#3b3f4a", stubble: 1 }), "🧍": L({ top: "#3f8fd6" }), "🧑": L({ top: "#3aa57a" }),
  "👩": L({ h: 0.95, w: 0.9, top: "#a34ec2", low: "#4a3a6a", scarf: "#7a3fb0", woman: 1, skin: 4 }), "👴": L({ h: 0.94, hair: "#e9e9e9", cut: "bald", top: "#8a6f4d", low: "#54493c", beard: "#eee", stoop: 1, glasses: 1 }),
  "👵": L({ h: 0.86, w: 1.05, woman: 1, top: "#5c7f6b", low: "#5c7f6b", scarf: "#f0ede4", robe: 1, stoop: 1, glasses: 1 }), "🧔": L({ beard: "#2a1c14", top: "#6b4f9b" }), "👳": L({ top: "#efe6d2", robe: 1, turban: "#f7f4ea", beard: "#3a2b20" }),
  "👨‍🏫": L({ top: "#e9eef3", low: "#36506e", tie: "#b3202f", glasses: 1, vest: "#4d6b8a" }), "👩‍🏫": L({ h: 0.96, w: 0.9, woman: 1, top: "#2f8f86", low: "#24506b", scarf: "#f2c14e", glasses: 1, skirt: 0.75, skin: 4 }),
  "👨‍💼": L({ suit: "#26324a", top: "#f4f6f8", low: "#26324a", tie: "#c0392b" }), "👷": L({ top: "#f0862a", low: "#3f4c63", helmet: "#ffce2e", vest: "#f7e03a", stubble: 1 }), "👨‍🌾": L({ top: "#7aa7c7", low: "#5b4a34", robe: 1, straw: 1, skin: 3, beard: "#4a3a2c" }),
  "👮": L({ top: "#dfe7ee", low: "#1f2f4a", cap: "#1f2f4a", badge: 1 }), "💂": L({ top: "#6f7a4a", low: "#5f6a40", steel: "#525c39", strap: 1, shoe: "#231d16", skin: 1 }), "🎖": L({ top: "#59683c", low: "#4c5a35", cap: "#59683c", badge: 1 }),
  "👨‍⚕️": L({ suit: "#ffffff", top: "#8fd0e0", low: "#53708a", steth: 1 }), "👩‍⚕️": L({ h: 0.96, w: 0.9, woman: 1, suit: "#ffffff", top: "#7fc7c4", low: "#456b80", scarf: "#cfe9ef", steth: 1 }), "🧑‍🔬": L({ suit: "#ffffff", top: "#b7c9f2", low: "#4b5c7c", goggles: 1 }),
  "👨‍🚒": L({ top: "#c8932b", low: "#c8932b", helmet: "#d3302b", stripe: 1 }), "👩‍🍳": L({ h: 0.96, woman: 1, top: "#ffffff", low: "#3c4654", chef: 1, scarf: "#f4f4f4", apron: "#e2574c" }), "🧑‍🚀": L({ astro: 1, top: "#eef2f5", low: "#eef2f5", shoe: "#cfd6db", h: 1.02, w: 1.25 }),
  "🤴": L({ robe: 1, top: "#8e2440", crown: 1, beard: "#3a2b20", cape: "#5e1430" }), "👨‍⚖️": L({ robe: 1, top: "#1d1d25", sash: "#2f9e57", hair: "#777" }), "🕵️": L({ suit: "#8a6a45", top: "#eee3d0", low: "#4b4038", hat: "#6d5234" }),
  "🏃": L({ top: "#20b2aa", low: "#222b3a", shorts: 1, shoe: "#ff5c39" }), "🏃‍♀️": L({ h: 0.95, w: 0.9, woman: 1, top: "#ff7aa8", low: "#2a2438", cut: "tails", shoe: "#4ad" }), "🎓": L({ top: "#1f2937", robe: 1, grad: 1 }), "🧑‍🎓": L({ top: "#1f2937", robe: 1, grad: 1 }),
};
Object.assign(FOLK, { "👱": FOLK["👨"], "🧓": FOLK["👴"], "🧕": FOLK["👩"], "👸": { ...FOLK["👩"], robe: 1, crown: 1 }, "🧑‍🏫": FOLK["👨‍🏫"], "👩‍💼": { ...FOLK["👩‍🏫"], top: "#33415c" }, "👩‍🌾": { ...FOLK["👩"], robe: 1, top: "#b5533c" }, "🧑‍🌾": FOLK["👨‍🌾"], "👩‍🔬": { ...FOLK["🧑‍🔬"], woman: 1, scarf: "#9bd" },
  "👨‍🔬": FOLK["🧑‍🔬"], "👨‍🔧": FOLK["👷"], "👨‍🏭": FOLK["👷"], "👨‍💻": FOLK["🧑"], "👨‍🎨": FOLK["🧔"], "👨‍🍳": { ...FOLK["👩‍🍳"], woman: 0, scarf: 0, h: 1 }, "🧑‍🍳": FOLK["👩‍🍳"], "👨‍✈️": FOLK["👮"], "🚶": FOLK["🧍"], "👩‍🎓": FOLK["🎓"], "🧑‍⚕️": FOLK["👨‍⚕️"], "🧑‍💼": FOLK["👨‍💼"], "🧑‍🚒": FOLK["👨‍🚒"], "🥷": { ...FOLK["🕵️"], suit: "#222" }, "💃": FOLK["👧"], "👫": FOLK["🧍"] });

const HIP = 0.92, SHO = 1.44, UP = 0.29, FORE = 0.27, THI = 0.425, SHIN = 0.4;
const limb = (b, c, r1, r2, len, o) => b.lat(c, [[0, 0.98 * r1], [r1 * 0.72, 0.7 * r1], [r1, 0], [lerp(r1, r2, 0.5) * 1.03, -len / 2], [r2, -len], [r2 * 0.72, -len - 0.7 * r2], [0, -len - 0.98 * r2]].reverse(), 0, 0, 0, { n: 14, ...o });

const MADE = new Map(), named = (g) => { const P = {}; g.traverse((o) => { if (o.name) P[o.name] = o; }); return P; };
/** One body per kind of person is built; everybody else is a copy that shares its shapes. */
export function person(f, tint) {
  const key = JSON.stringify(f) + (tint || ""); if (!MADE.has(key)) MADE.set(key, body(f, tint));
  const m = MADE.get(key), obj = m.obj.clone(true), P = named(obj);
  return { ...m, obj, P, parts: P, eyes: P.eyes, pose(q) { pose(P, q, this.scale, m.f); } };
}
export const forget = () => { for (const m of MADE.values()) m.obj.traverse((o) => o.geometry?.dispose()); MADE.clear(); };
function body(f, tint) {
  f = { ...f }; if (tint) f.top = tint;
  const skin = SKINS[f.skin ?? 2], arm = f.suit || f.top, long = f.suit || f.robe || f.woman || f.astro || f.steel, H = (f.head || 1), big = f.astro ? 1.35 : 1;
  const b = new Builder();
  b.part("hips", 0, HIP, 0, (h) => {
    h.sph(f.robe ? f.top : f.low, 0.165, 0, 0, 0, { s: [1.04, 0.82, 0.8], m: "cloth" });
    if (f.skirt) h.lat(f.low, [[0.15, 0.08], [0.17, 0], [0.21, -f.skirt * 0.5], [0.27, -f.skirt], [0.25, -f.skirt - 0.01], [0.1, -f.skirt * 0.3]], 0, 0, 0, { m: "cloth", s: [1, 1, 0.86] });
    if (f.robe) h.lat(f.top, [[0.17, 0.12], [0.185, 0], [0.215, -0.3], [0.255, -0.62], [0.275, -0.8], [0.255, -0.81], [0.1, -0.3]], 0, 0, 0, { m: "cloth", s: [1, 1, 0.84] });
  });
  b.part("body", 0, HIP, 0, (d) => {
    const w = f.w * big, c = f.suit || f.top;
    d.lat(c, [[0, -0.03], [0.15, -0.02], [0.172, 0.05], [0.165, 0.18], [0.187, 0.32], [0.202, 0.42], [0.192, 0.5], [0.115, 0.57], [0.055, 0.6], [0, 0.6]], 0, 0, 0, { m: "cloth", s: [w, 1, 0.68 * (f.astro ? 1.35 : 1)] });
    d.cyl(skin, 0.052, 0.06, 0.13, 0, 0.61, 0, { m: "skin" });
    if (f.suit) { d.ext(f.top, [[-0.055, 0.56], [0.055, 0.56], [0, 0.26]], 0.02, 0, 0, 0.128, { b: 0.004, m: "cloth", r: [-4, 0, 0] }); for (const k of [-1, 1]) d.box(f.suit, 0.045, 0.27, 0.016, k * 0.055, 0.43, 0.137, { r: [-5, 0, k * 11], m: "cloth" }); }
    if (!f.suit && !f.robe && !f.astro && !f.scarf) d.tor(f.top, 0.068, 0.02, 0, 0.578, 0, { r: [90, 0, 0], m: "cloth", s: [1, 1, 0.9] });
    if (f.tie) { d.ext(f.tie, [[-0.018, 0.24], [0, 0], [0.026, -0.05], [0, -0.09], [-0.026, -0.05]].map(([x, y]) => [x, y]).concat([]), 0.018, 0, 0.32, 0.143, { b: 0.003 }); d.box(f.tie, 0.034, 0.21, 0.018, 0, 0.42, 0.14, { r: [-5, 0, 0] }); }
    if (f.vest) { for (const k of [-1, 1]) d.box(f.vest, 0.115, 0.44, 0.05, k * 0.095, 0.27, 0.105, { r: [-3, 0, 0], m: "cloth", b: 0.02 }); d.box(f.vest, 0.32, 0.46, 0.05, 0, 0.27, -0.1, { m: "cloth", b: 0.02 }); }
    if (f.apron) d.box(f.apron, 0.25, 0.42, 0.03, 0, 0.12, 0.132, { m: "cloth" });
    if (f.strap) { d.box("#4a3b24", 0.05, 0.62, 0.025, 0, 0.29, 0.118, { r: [-4, 0, 38] }); d.lat("#4a3b24", [[0.176, 0.02], [0.186, 0.02], [0.186, 0.075], [0.176, 0.075]], 0, 0, 0, { hard: 1, s: [1, 1, 0.72] }); d.box("gold", 0.05, 0.05, 0.02, 0, 0.045, 0.135, { m: "metal" }); }
    if (f.badge) { d.ext("gold", star(5, 0.034, 0.015), 0.014, 0.085, 0.4, 0.145, { b: 0.003, m: "metal" }); for (const k of [-1, 1]) d.box("gold", 0.075, 0.018, 0.05, k * 0.14, 0.535, 0, { m: "metal" }); }
    if (f.sash) d.box(f.sash, 0.075, 0.66, 0.03, 0, 0.27, 0.118, { r: [-4, 0, 36], m: "cloth" });
    if (f.steth) d.tube("#333", [[-0.06, 0.58, 0.02], [-0.085, 0.45, 0.13], [0, 0.33, 0.16], [0.085, 0.45, 0.13], [0.06, 0.58, 0.02]], 0.009).sph("silver", 0.024, 0, 0.3, 0.16, { m: "metal" });
    if (f.cape) d.lat(f.cape, [[0.12, 0.56], [0.22, 0.42], [0.27, 0], [0.34, -0.8]], 0, 0, -0.035, { m: "cloth", s: [1, 1, 0.75] });
    if (f.astro) { d.box("#d5dde2", 0.34, 0.46, 0.18, 0, 0.32, -0.23, { b: 0.05 }); d.box("#2b4b7c", 0.16, 0.1, 0.05, 0, 0.25, 0.185); d.sph("rose", 0.014, -0.04, 0.26, 0.215).sph("good", 0.014, 0.04, 0.26, 0.215); }
    if (f.stripe) d.lat("#f7e96a", [[0.178, 0.1], [0.182, 0.1], [0.182, 0.14], [0.176, 0.14]], 0, 0, 0, { hard: 1, s: [1, 1, 0.7] });
    d.part("head", 0, 0.665, 0.012, (h) => head(h, f, skin, H));
  });
  for (const k of [-1, 1]) {
    const n = k < 0 ? "R" : "L";
    b.part("up" + n, 0, 0, 0, (a) => { limb(a, arm, 0.058 * big, 0.05 * big, UP, { m: "cloth" }); });
    b.part("fore" + n, 0, 0, 0, (a) => {
      if (long) { limb(a, arm, 0.051 * big, 0.043 * big, FORE - 0.03, { m: "cloth" }); } else { a.cyl(f.top, 0.057, 0.06, 0.07, 0, 0.02, 0, { m: "cloth" }); limb(a, skin, 0.045, 0.033, FORE - 0.02, { m: "skin" }); }
      const g = f.astro ? "#c9d1d6" : skin, y = -FORE - 0.035, m = f.astro ? "satin" : "skin";
      a.sph(g, 0.042, 0, y, 0.004, { s: [0.72, 1.1, 1], m });
      for (let i = 0; i < 4; i++) a.cap(g, 0.012, 0.042, 0, y - 0.055 + Math.abs(i - 1.4) * 0.006, 0.03 - i * 0.02, { m, n: 7, r: [6 - i * 4, 0, 0] });
      a.cap(g, 0.0125, 0.032, 0, y - 0.004, 0.046, { m, n: 7, r: [-42, 0, 0] });
    });
    const long2 = f.robe || f.skirt > 0.6;
    b.part("thi" + n, 0, 0, 0, (a) => { if (!long2) limb(a, f.low, 0.092 * big, 0.068 * big, THI, { m: "cloth" }); });
    b.part("shin" + n, 0, 0, 0, (a) => { if (f.robe) return; f.shorts || (f.skirt && f.kid) ? limb(a, skin, 0.062, 0.042, SHIN - 0.02, { m: "skin" }) : limb(a, f.low, 0.067 * big, 0.055 * big, SHIN - 0.02, { m: "cloth" }); });
    b.part("foot" + n, 0, 0, 0, (a) => { a.box(f.shoe, 0.092 * big, 0.075, 0.23, 0, -0.012, 0.055, { b: 0.036 }); a.sph(f.shoe, 0.048, 0, 0.012, -0.01, { s: [1, 1, 1.1] }); a.box(f.shoe === "#2b2b30" ? "#15151a" : "#f0f0f0", 0.096 * big, 0.02, 0.236, 0, -0.045, 0.055, { b: 0.009 }); });
  }
  const g = b.done(), s = f.h, hold = new T.Group(); hold.add(g); g.scale.setScalar(s);
  return { obj: hold, w: 0.62 * Math.max(0.8, s) * f.w, h: 1.86 * s + (H - 1) * 0.12, d: 0.5, person: 1, scale: s, f, stands: 1 };
}
export const star = (n, R, r) => Array.from({ length: n * 2 }, (_, i) => { const a = Math.PI / 2 + (i * Math.PI) / n, q = i % 2 ? r : R; return [q * Math.cos(a), q * Math.sin(a)]; });

function head(h, f, skin, H) {
  const s = H * 0.94, S = (o = {}) => ({ m: "skin", ...o }), at = (y) => 0.12 * s + y * s;
  h.lat(skin, [[0, -0.135], [0.045, -0.13], [0.083, -0.095], [0.107, -0.04], [0.119, 0.03], [0.121, 0.08], [0.108, 0.135], [0.068, 0.175], [0, 0.187]].map(([r, y]) => [r * s, y * s]), 0, at(0), 0, S({ s: [1, 1, 1.1], k: 0.05 }));
  for (const k of [-1, 1]) {
    h.sph(skin, 0.03 * s, k * 0.121 * s, at(0.012), -0.008 * s, S({ s: [0.45, 1, 0.75] }));
    h.sph("#ffffff", 0.0235 * s, k * 0.0465 * s, at(0.032), 0.1105 * s, { m: "gloss", s: [1.12, 1, 0.55], k: 0, n: 14 });
    h.sph("#3a2414", 0.0135 * s, k * 0.0455 * s, at(0.031), 0.1212 * s, { m: "gloss", s: [1, 1.05, 0.42], k: 0, n: 12 });
    h.sph("#ffffff", 0.0038 * s, k * 0.0455 * s + 0.005 * s, at(0.037), 0.1268 * s, { m: "glow", k: 0, n: 8 });
    if (!f.woman || f.robe) h.cap(f.beard && !f.stoop ? f.beard : f.hair === "#e9e9e9" ? "#ddd" : "#2a1c14", 0.0062 * s, 0.036 * s, k * 0.047 * s, at(0.068), 0.1185 * s, { r: [0, k * 18, 90 - k * 8] }); else h.cap("#2a1c14", 0.0042 * s, 0.038 * s, k * 0.047 * s, at(0.067), 0.1185 * s, { r: [0, k * 18, 90 - k * 10] });
    if (f.kid || f.woman) h.sph("#f08a78", 0.02 * s, k * 0.071 * s, at(-0.018), 0.094 * s, S({ s: [1, 0.7, 0.35] }));
  }
  h.lat(skin, [[0, 0.05], [0.008, 0.035], [0.0135, 0.008], [0.0155, -0.006], [0.009, -0.016], [0, -0.018]].map(([r, y]) => [r * s, y * s]), 0, at(-0.004), 0.126 * s, S({ s: [1, 1, 1.15], r: [-9, 0, 0], n: 10 }));
  h.tor(f.woman ? "#c4475a" : "#9c4a42", 0.03 * s, 0.0052 * s, 0, at(-0.033), 0.1165 * s, { arc: 120, r: [-14, 0, 210] });
  const hair = f.hair, hr = { m: "matte" };
  if (f.beard) { h.lat(f.beard, [[0, -0.16], [0.05, -0.155], [0.094, -0.105], [0.115, -0.045], [0.121, -0.005], [0.11, -0.005], [0.06, -0.09], [0, -0.1]].map(([r, y]) => [r * s, y * s]), 0, at(-0.004), 0.004 * s, { ...hr, s: [1, 1, 1.1] }); h.cap(f.beard, 0.0095 * s, 0.05 * s, 0, at(-0.028), 0.1255 * s, { ...hr, r: [0, 0, 90] }); h.sph(skin, 0.033 * s, 0, at(-0.045), 0.098 * s, S({ s: [1, 0.45, 0.7] })); h.tor("#9c4a42", 0.022 * s, 0.0052 * s, 0, at(-0.036), 0.1215 * s, { arc: 120, r: [-14, 0, 210] }); }
  if (f.astro) { h.sph("#eef2f5", 0.2 * s, 0, at(0.02), -0.012, { cut: 1 }).sph("#f3b13c", 0.178 * s, 0, at(0.025), 0.045, { m: "chrome", s: [1, 0.82, 1] }); return; }
  if (f.scarf) {
    const c = f.scarf; h.sph(c, 0.139 * s, 0, at(0.044), -0.034 * s, { m: "cloth", s: [1.02, 1.12, 1.02] });
    h.lat(c, [[0.105, 0.115], [0.132, 0.06], [0.14, 0], [0.13, -0.06], [0.1, -0.12], [0.082, -0.14], [0.11, -0.17], [0.19, -0.235], [0.17, -0.245], [0.06, -0.17]].map(([r, y]) => [r * s, y * s]), 0, at(0.0), -0.03 * s, { m: "cloth", s: [1, 1, 1.02] });
    h.tor(c, 0.098 * s, 0.017 * s, 0, at(0.022), 0.066 * s, { m: "cloth", s: [1, 1.3, 1], r: [-4, 0, 0] });
  } else if (f.cut !== "bald") {
    h.sph(hair, 0.134 * s, 0, at(0.068), -0.008 * s, { ...hr, s: [1, 1.03, 1.12], cut: 0.5, r: [-12, 0, 0] }); h.sph(hair, 0.122 * s, 0, at(0.03), -0.035 * s, { ...hr, s: [1.04, 1.1, 1] });
    if (f.cut !== "tuft") for (let i = 0; i < 6; i++) h.sph(hair, 0.036 * s, (i - 2.5) * 0.036 * s, at(0.142 - Math.abs(i - 2.2) * 0.012), (0.106 - Math.abs(i - 2.5) * 0.009) * s, { ...hr, s: [1, 0.72, 0.7], n: 10 });
    if (f.cut === "tails") for (const k of [-1, 1]) h.lat(hair, [[0, 0.03], [0.034, 0], [0.043, -0.07], [0.027, -0.16], [0, -0.2]].map(([r, y]) => [r * s, y * s]), k * 0.15 * s, at(0.04), -0.03 * s, { ...hr, r: [0, 0, k * 16] }).sph("#ffd34d", 0.022 * s, k * 0.14 * s, at(0.06), -0.028 * s);
  } else for (const k of [-1, 1]) h.sph(hair, 0.05 * s, k * 0.095 * s, at(0.03), -0.045 * s, { ...hr, s: [0.7, 1.1, 1.2] });
  if (f.glasses) { for (const k of [-1, 1]) h.tor("#26262b", 0.031 * s, 0.0036 * s, k * 0.0465 * s, at(0.031), 0.1335 * s, { n: 20 }); h.box("#26262b", 0.03 * s, 0.005, 0.005, 0, at(0.036), 0.1345 * s); for (const k of [-1, 1]) h.box("#26262b", 0.004, 0.005, 0.13 * s, k * 0.111 * s, at(0.034), 0.07 * s, { r: [0, k * -14, 0] }); }
  if (f.goggles) h.box("#79c7e8", 0.19 * s, 0.06 * s, 0.04 * s, 0, at(0.034), 0.124 * s, { m: "jelly", b: 0.02 }).box("#333", 0.25 * s, 0.018, 0.02, 0, at(0.034), 0.07 * s);
  if (f.turban) { h.sph(f.turban, 0.14 * s, 0, at(0.1), -0.01, { m: "cloth", s: [1.05, 0.72, 1.08] }); for (let i = 0; i < 4; i++) h.tor(f.turban, 0.118 * s, 0.03 * s, 0, at(0.085 + i * 0.021), -0.006, { m: "cloth", r: [90 + (i % 2 ? 9 : -9), i % 2 ? 7 : -7, 0], s: [1 - i * 0.06, 1 - i * 0.06, 1] }); }
  if (f.helmet) { h.sph(f.helmet, 0.153 * s, 0, at(0.078), -0.004, { m: "gloss", cut: 0.5, s: [1, 1, 1.1] }).cyl(f.helmet, 0.168 * s, 0.172 * s, 0.013, 0, at(0.079), 0.016 * s, { m: "gloss", s: [1, 1, 1.12] }).box(f.helmet, 0.036, 0.03, 0.26 * s, 0, at(0.226), -0.002, { m: "gloss", b: 0.014 }); }
  if (f.steel) h.lat(f.steel, [[0, 0.225], [0.09, 0.205], [0.138, 0.14], [0.15, 0.08], [0.178, 0.055], [0.17, 0.05], [0.12, 0.07]].map(([r, y]) => [r * s, y * s]), 0, at(0), -0.002, { s: [1, 1, 1.1], m: "matte" });
  if (f.cap) { h.lat(f.cap, [[0.12, 0.1], [0.127, 0.135], [0.165, 0.18], [0.14, 0.205], [0, 0.21]].map(([r, y]) => [r * s, y * s]), 0, at(0), -0.004, { m: "cloth", s: [1, 1, 1.05] }).box("#14161c", 0.2 * s, 0.012, 0.1 * s, 0, at(0.103), 0.125 * s, { r: [14, 0, 0], b: 0.005, m: "gloss" }).sph("gold", 0.018, 0, at(0.155), 0.147 * s, { m: "metal" }); }
  if (f.straw) h.lat("#e2bd6b", [[0, 0.24], [0.08, 0.235], [0.118, 0.2], [0.127, 0.12], [0.25, 0.09], [0.27, 0.1], [0.25, 0.08], [0.11, 0.1]].map(([r, y]) => [r * s, y * s]), 0, at(0), 0, { m: "wool" });
  if (f.hat) h.lat(f.hat, [[0, 0.23], [0.09, 0.235], [0.118, 0.2], [0.127, 0.12], [0.2, 0.1], [0.2, 0.09], [0.11, 0.1]].map(([r, y]) => [r * s, y * s]), 0, at(0), 0, { m: "cloth" });
  if (f.chef) h.lat("#ffffff", [[0.118, 0.1], [0.12, 0.18], [0.16, 0.23], [0.16, 0.3], [0.1, 0.33], [0, 0.33]].map(([r, y]) => [r * s, y * s]), 0, at(0), 0, { m: "cloth" });
  if (f.crown) { h.cyl("gold", 0.13 * s, 0.122 * s, 0.055, 0, at(0.145), 0, { m: "metal", s: [1, 1, 1.08] }); for (let i = 0; i < 8; i++) { const a = (i * Math.PI) / 4; h.cyl("gold", 0, 0.026, 0.06, Math.cos(a) * 0.123 * s, at(0.145) + 0.055, Math.sin(a) * 0.133 * s, { m: "metal", n: 8 }).sph(i % 2 ? "rose" : "sky", 0.012, Math.cos(a) * 0.128 * s, at(0.147), Math.sin(a) * 0.139 * s, { m: "gloss", n: 8 }); } }
  if (f.grad) { h.box("#15181f", 0.31, 0.014, 0.31, 0, at(0.215), 0, { r: [0, 45, 0], m: "cloth" }).cyl("#15181f", 0.115 * s, 0.128 * s, 0.09, 0, at(0.155), 0, { m: "cloth" }).tube("gold", [[0, at(0.225), 0], [0.13, at(0.226), 0.05], [0.165, at(0.16), 0.07]], 0.006); }
}

// ---------------------------------------------------------------- how a body moves
const DOWN = V(0, -1, 0), q0 = new T.Quaternion(), a0 = V(), b0 = V(), c0 = V(), d0 = V();
/** Two bones from A to B, bending towards the pole. */
function reach(up, low, A, B, l1, l2, pole) {
  a0.subVectors(B, A); let d = a0.length(); const most = (l1 + l2) * 0.999; if (d > most) { B = b0.copy(A).addScaledVector(a0, most / d); d = most; a0.subVectors(B, A); } d = Math.max(d, 0.02); a0.divideScalar(d);
  const along = clamp((l1 * l1 - l2 * l2 + d * d) / (2 * d), -l1, l1), side = Math.sqrt(Math.max(0, l1 * l1 - along * along));
  c0.copy(pole).addScaledVector(a0, -pole.dot(a0)).normalize(); d0.copy(A).addScaledVector(a0, along).addScaledVector(c0, side);
  up.position.copy(A); up.quaternion.setFromUnitVectors(DOWN, a0.subVectors(d0, A).normalize()); low.position.copy(d0); low.quaternion.setFromUnitVectors(DOWN, a0.subVectors(B, d0).normalize());
}
const STEP = 0.58;
/** q: clock, dist (how far it has walked), gait 0..1, lean, sit, bend, hands {R,L}: [weight, point in the person's own space], up (cheering), look (turn of the head), nod, seed */
function pose(P, q, s, f) {
  const { gait = 0, sit = 0, lean = 0, clock = 0, seed = 0, up = 0 } = q, ph = (((q.dist || 0) / s / (2 * STEP)) % 1 + 1) % 1, breath = Math.sin(clock * 1.7 + seed) * 0.006, run = q.run || 0;
  const bob = gait * (Math.abs(Math.sin(ph * 6.2832)) * 0.028 - 0.03 - run * 0.02), sway = (1 - gait) * Math.sin(clock * 0.8 + seed) * 0.008;
  const hip = V(sway, HIP + bob - 0.012 - (q.bend || 0) * 0.32 - (f.stoop ? 0.02 : 0), 0); if (sit) hip.y = lerp(hip.y, 0.5, sit);
  P.hips.position.copy(hip); P.hips.rotation.set(lean * 0.35, Math.sin(ph * 6.2832) * 0.14 * gait, 0);
  P.body.position.copy(hip).setY(hip.y + breath * 0.3); const L1 = lean + gait * (0.05 + run * 0.2) + (f.stoop ? 0.16 : 0) + (q.bend || 0) * 0.75 + (q.lie || 0);
  P.body.rotation.set(L1, -Math.sin(ph * 6.2832) * 0.16 * gait, sway * 2);
  P.head.rotation.set(-L1 * 0.72 + (q.nod || 0) + Math.sin(clock * 0.9 + seed * 2) * 0.025, (q.look || 0) + (1 - gait) * Math.sin(clock * 0.5 + seed) * 0.12, Math.sin(clock * 0.6 + seed) * 0.03);
  P.body.updateMatrix();
  for (const k of [-1, 1]) {
    const n = k < 0 ? "R" : "L", u = (ph + (k < 0 ? 0 : 0.5)) % 1, stance = u < 0.5, w = stance ? u * 2 : (u - 0.5) * 2, st = STEP * (1 + run * 0.35);
    const fz = stance ? lerp(st / 2, -st / 2, w) : lerp(-st / 2, st / 2, smooth(w)), fy = stance ? 0 : Math.sin(w * Math.PI) * (0.1 + run * 0.16), tip = stance ? (w > 0.75 ? (w - 0.75) * 2.2 : w < 0.15 ? -(0.15 - w) * 2 : 0) : lerp(0.55, -0.3, w);
    const foot = V(k * 0.092, 0.055 + fy * gait, fz * gait + (1 - gait) * (k * 0.015)); if (sit) foot.lerp(V(k * 0.1, 0.055 + (q.sitUp || 0), 0.46), sit); if (q.tuck) foot.y += q.tuck * 0.3;
    const h = V(k * 0.085, -0.02, 0).applyEuler(P.hips.rotation).add(hip), ank = foot.clone().setY(foot.y + 0.035);
    reach(P["thi" + n], P["shin" + n], h, ank, THI, SHIN, V(k * 0.05, 0, 1)); const fo = P["foot" + n]; fo.position.copy(P["shin" + n].position).add(a0.set(0, -SHIN, 0).applyQuaternion(P["shin" + n].quaternion)).setY(P["shin" + n].position.y + a0.y - 0.02); fo.rotation.set(tip * gait, k * 0.12, 0);
    const sh = V(k * 0.188 * (f.w || 1) * (f.astro ? 1.15 : 1), SHO - HIP - 0.035, 0).applyMatrix4(P.body.matrix), sw = Math.sin((ph + (k < 0 ? 0.5 : 0)) * 6.2832 + 1.2) * gait;
    const rest = V(k * (0.265 * (f.w || 1) + (f.robe ? 0.02 : 0)), HIP - 0.075 + bob + Math.abs(sw) * 0.05 + run * 0.28 * gait, 0.05 + sw * (0.24 + run * 0.08) + lean * 0.3 + run * 0.12 * gait); if (sit) rest.lerp(V(k * 0.13, 0.62, 0.3), sit);
    if (up) rest.lerp(V(k * (0.34 + Math.sin(clock * 9 + k) * 0.03), 1.95 + Math.sin(clock * 9 + k * 2) * 0.04, 0.08), up);
    const hd = q["hand" + n]; if (hd && hd[0] > 0) rest.lerp(hd[1], hd[0]);
    const dir = a0.subVectors(rest, sh); const over = dir.length(); if (over > UP + FORE) rest.copy(sh).addScaledVector(dir, (UP + FORE) * 0.995 / over);
    reach(P["up" + n], P["fore" + n], sh, rest.clone(), UP, FORE, V(k * 0.7, -0.8, -0.75)); P["fore" + n].rotateY(k * 0.2);
  }
}
export const POSE = { SHO, HIP, UP, FORE };
for (const k of Object.keys(FOLK)) FOLK[k.replace(/\ufe0f/g, "")] ||= FOLK[k]; // a doctor is a doctor with or without the sign for "in colour"
