// The drawn things (atoms, tanks, cards, magnets...) and the shelf every other model is put on. A model stands on y = 0, x to the right.
import { Builder, PAL, RAD, T, V, col, picture, rnd, shape } from "./kit.js";
import { FOLK, person, star } from "./people.js";

/** name -> { size: how tall or wide it is on the stage, make(b, o), ...what else is known about it } */
export const SHELF = new Map();
export const def = (names, size, make, more = {}) => names.split(" ").forEach((n) => SHELF.set(n, { size, make, ...more }));
export const COLOURS = { red: "rose", pink: "#f58ab8", blue: "sky", green: "good", yellow: "sun", orange: "orange", gold: "gold", purple: "violet", teal: "brand", white: "#f4f7f7", grey: "grey", gray: "grey", black: "#2a2e35", brown: "wood", ink: "#f4f7f7", soft: "#9fb2b8" };
export const tone = (c, own) => (c ? COLOURS[String(c).toLowerCase()] || (PAL[c] ? c : /^#/.test(c) ? c : own) : own);
export const FONT = "'Cairo','Segoe UI',Roboto,'Noto Sans Arabic','Noto Naskh Arabic',Tahoma,sans-serif";
export const words = (t, o = {}) => (g, w, h) => {
  if (o.bg) { g.fillStyle = o.bg; g.fillRect(0, 0, w, h); }
  let s = h * (o.k || 0.62); g.textAlign = "center"; g.textBaseline = "middle"; g.font = `800 ${s}px ${FONT}`;
  const wide = g.measureText(t).width; if (wide > w * 0.88) { s *= (w * 0.88) / wide; g.font = `800 ${s}px ${FONT}`; }
  g.fillStyle = o.fg || "#fff"; g.fillText(t, w / 2, h * (o.y || 0.54));
};
const light = (c) => { const { r, g, b } = col(c); return 0.3 * r + 0.59 * g + 0.11 * b > 0.34; };
export const inkOn = (c) => (light(c) ? "#062a31" : "#ffffff");

// ---------------------------------------------------------------- particles and matter
export const ATOMS = { H: "#f4f7f7", C: "#4a545c", O: "#ee3f3f", N: "#3f6df2", Cl: "#35c95f", Na: "#9a63e6", S: "#f3cf2e", Fe: "#d8793a", Cu: "#d9814a", Mg: "#57d08c", Ca: "#7fdc6a", K: "#8d4fd8", Zn: "#8aa0b8", Al: "#b9c2c9", Li: "#c06ae0", He: "#aef3ff", Ne: "#ff8fc0", F: "#8de36a", P: "#ff9d3c", Si: "#d8b98a", Br: "#a5402c", I: "#7a2fa8", Ag: "#d5dbe0", Pb: "#6d7580", B: "#f0b0a0", Be: "#b8e36a", Ar: "#8fd8e8", U: "#6fbf5f" };
const RAD_ = { H: 0.17, He: 0.17, C: 0.25, N: 0.24, O: 0.24, Na: 0.31, K: 0.34, Ca: 0.33, Fe: 0.31, Cu: 0.3, Cl: 0.3, S: 0.29 };
export const atomR = (e) => RAD_[e] || 0.27;
export function atomBall(b, e, x, y, z, k = 1, letter = true) {
  const r = atomR(e) * k; b.sph(ATOMS[e] || "sky", r, x, y, z, { m: "gloss", k: 0.1 });
  if (letter) b.sign(words(e, { fg: inkOn(ATOMS[e] || "#3d9df2"), k: 0.74 }), r * 1.35, r * 1.35, x, y, z + r * 1.02, { clear: 1 });
}
export function parse(f) {
  const t = String(f).replace(/[₀-₉]/g, (c) => "₀₁₂₃₄₅₆₇₈₉".indexOf(c)), out = [];
  t.replace(/\(([A-Za-z\d]+)\)(\d*)|([A-Z][a-z]?)(\d*)/g, (_, g, n, e, k) => { if (g) for (let i = 0; i < (+n || 1); i++) out.push(...parse(g)); else for (let i = 0; i < (+k || 1); i++) out.push(e); });
  return out;
}
/** Where the atoms of a molecule really sit. -> [[element, x, y, z]], [[i, j, how many bonds]] */
export function molecule(f) {
  const e = parse(f), n = e.length, A = [], B = [], L = 0.42, count = {}; e.forEach((x) => (count[x] = (count[x] || 0) + 1));
  const put = (x, ...p) => A.push([x, ...p]) - 1;
  if (n === 1) put(e[0], 0, 0, 0);
  else if (n === 2) { put(e[0], -L / 2, 0, 0); put(e[1], L / 2, 0, 0); B.push([0, 1, { O2: 2, N2: 3, CO: 3 }[f] || 1]); }
  else if (f === "H2O" || f === "SO2" || f === "H2S" || f === "NO2") { const mid = e.find((x) => count[x] === 1), o = e.find((x) => x !== mid), a = f === "SO2" || f === "NO2" ? 30 : 38; put(mid, 0, 0.09, 0); for (const k of [-1, 1]) { put(o, k * L * Math.cos(a * RAD), 0.09 - L * Math.sin(a * RAD), 0); B.push([0, A.length - 1, o === "O" ? 2 : 1]); } }
  else if (f === "CO2") { put("C", 0, 0, 0); for (const k of [-1, 1]) { put("O", k * 0.47, 0, 0); B.push([0, A.length - 1, 2]); } }
  else if (count.C && count.C <= 8 && (count.H || 0) > 1 && !e.some((x) => !"CHO".includes(x) )) {
    const c = count.C, dbl = count.H === 2 * c && !count.O && c > 1, tri = count.H === 2 * c - 2 && !count.O && c > 1; let h = count.H, oh = count.O || 0;
    for (let i = 0; i < c; i++) { put("C", (i - (c - 1) / 2) * 0.45, dbl || tri ? 0 : (i % 2 ? -0.1 : 0.1) * (c > 1), 0); if (i) B.push([i - 1, i, i === 1 ? (tri ? 3 : dbl ? 2 : 1) : 1]); }
    const free = A.map((_, i) => (i ? 0 : 0)); B.forEach(([i, j, k]) => { free[i] += k; free[j] += k; });
    if (oh) { const i = c - 1, p = put("O", A[i][1] + 0.42, A[i][2] + 0.14, 0); B.push([i, p, 1]); free[i]++; const q = put("H", A[p][1] + 0.3, A[p][2] - 0.18, 0); B.push([p, q, 1]); h--; if (oh > 1) { const r = put("O", A[i][1] + 0.05, A[i][2] - 0.47, 0); B.push([i, r, 2]); free[i] += 2; } }
    for (let i = 0; i < c; i++) {
      const [, cx, cy] = A[i], up = cy >= 0 ? 1 : -1, room = 4 - free[i], end = i === 0 ? -1 : 1, spots = c === 1 && !oh ? [[-0.36, -0.14, 0.12], [0.36, -0.14, 0.12], [0, 0.38, 0], [0, -0.16, -0.36]] : dbl ? [[end * 0.22, 0.34, 0], [end * 0.22, -0.34, 0]] : tri ? [[end * 0.4, 0, 0]] : (i === 0 || i === c - 1) ? [[0.08 * end, up * 0.34, 0.2], [0.08 * end, up * 0.34, -0.2], [end * 0.38, -up * 0.14, 0]] : [[0, up * 0.33, 0.2], [0, up * 0.33, -0.2]];
      for (let k = 0; k < room && h > 0; k++, h--) { const s = spots[k] || [0, 0.3, 0.2]; const p = put("H", cx + s[0], cy + s[1], s[2]); B.push([i, p, 1]); }
    }
  } else {
    const mid = Object.keys(count).filter((x) => x !== "H" && count[x] === 1)[0] || e.find((x) => x !== "H") || e[0], rest = e.slice(); rest.splice(rest.indexOf(mid), 1); put(mid, 0, 0, 0);
    const m = rest.length, P = m === 4 ? [[-0.36, -0.14, 0.12], [0.36, -0.14, 0.12], [0, 0.38, 0], [0, -0.16, -0.36]] : m === 3 ? [[-0.36, -0.12, 0.1], [0.36, -0.12, 0.1], [0, 0.3, -0.2]] : rest.map((_, i) => { const a = 1.5708 + (i * 6.2832) / m; return [0.42 * Math.cos(a), 0.42 * Math.sin(a), 0]; });
    rest.forEach((x, i) => { put(x, ...P[i]); B.push([0, i + 1, 1]); });
  }
  return [A, B];
}
export function drawMolecule(b, f, k = 1, letters = true) {
  const [A, B] = molecule(f), near = Math.max(...A.map((a) => a[3]));
  for (const [i, j, n] of B) { const p = A[i], q = A[j], m = [0.5 * (p[1] + q[1]), 0.5 * (p[2] + q[2]), 0.5 * (p[3] + q[3])]; for (let s = 0; s < n; s++) { const o = (s - (n - 1) / 2) * 0.085; b.tube("#c9d2d8", [[p[1] * k, (p[2] + o) * k, p[3] * k], [q[1] * k, (q[2] + o) * k, q[3] * k]], 0.03 * k, { hard: 1, n: 1, q: 8 }); } }
  for (const a of A) atomBall(b, a[0], a[1] * k, a[2] * k, a[3] * k, k * 0.86, letters && (a[3] >= near - 0.25));
}
def("dot", 0.24, (b, o) => b.sph(tone(o.c, "sky"), 0.12, 0, 0.12, 0, { m: "gloss" }), { most: 12, tiny: 1 });
def("ball", 0.72, (b, o) => b.sph(tone(o.c, "sun"), 0.36, 0, 0.36, 0, { m: "gloss", n: 30 }), { most: 12, roll: 1 });
for (const [n, c, t] of [["charge+", "#f04a5e", "+"], ["charge-", "#3d8df2", "−"]]) def(n, 0.46, (b) => { b.sph(c, 0.23, 0, 0.23, 0, { m: "gloss" }); b.box("#fff", 0.2, 0.05, 0.03, 0, 0.23, 0.215, { m: "matte" }); if (t === "+") b.box("#fff", 0.05, 0.2, 0.03, 0, 0.23, 0.215, { m: "matte" }); }, { most: 10, tiny: 1 });

// ---------------------------------------------------------------- bodies and containers
def("block", 0.92, (b, o) => { const c = tone(o.c, "#c98d4e"), wood = !o.c; b.box(c, 1, 0.9, 0.9, 0, 0.45, 0, { m: wood ? "wood" : "satin", b: 0.04 }); if (wood) { for (const y of [0.09, 0.81]) for (const z of [-1, 1]) b.box("#a56f38", 1.03, 0.13, 0.05, 0, y, z * 0.445, { m: "wood", b: 0.015 }); for (const x of [-0.44, 0.44]) for (const z of [-1, 1]) b.box("#a56f38", 0.13, 0.66, 0.05, x, 0.45, z * 0.448, { m: "wood", b: 0.015 }); } }, { most: 4, seat: { y: 0.9 } });
def("wall", 2.3, (b, o) => { for (let r = 0; r < 8; r++) for (let k = 0; k < 3; k++) b.box(tone(o.c, "#c0573f"), 0.3, 0.255, 0.5, 0, 0.14 + r * 0.275, (k - 1) * 0.54 + (r % 2 ? 0.13 : -0.13), { m: "plaster", b: 0.03 }); });
def("tank", 1.75, (b, o) => { const c = tone(o.c, "sky"); b.part("level", 0, 0.05, 0, (l) => { l.cyl(c, 0.72, 0.72, 1, 0, 0.5, 0, { m: "jelly", n: 36 }); l.cyl(c, 0.725, 0.725, 0.012, 0, 1, 0, { m: "gloss", n: 36, k: 0 }); }); b.lat("#cfeef2", [[0, 0], [0.76, 0], [0.8, 0.05], [0.8, 1.72], [0.84, 1.75]], 0, 0, 0, { m: "glass", hard: 1, n: 40 }); b.tor("#e9fbff", 0.82, 0.025, 0, 1.75, 0, { r: [90, 0, 0] }); b.cyl("#6d8791", 0.84, 0.88, 0.06, 0, -0.01, 0, { m: "dull", n: 40 }); }, { level: 1.62, start: 0.6, seat: { y: 0.1, in: 1 }, keep: 1 });
def("bar", 2.4, (b, o) => { b.part("level", 0, 0.06, 0, (l) => l.box(tone(o.c, "brand"), 0.56, 1, 0.56, 0, 0.5, 0, { m: "gloss", b: 0.02 })); b.box("#5f7f88", 0.86, 0.07, 0.86, 0, 0.03, 0, { m: "dull" }); b.box("#dff6f4", 0.64, 2.3, 0.64, 0, 1.2, 0, { m: "ghost", b: 0.04 }); }, { level: 2.25, start: 0.5, keep: 1 });
def("tube", 5.8, (b, o) => { const c = tone(o.c, "#e2485a"); b.lat(c, [[0.62, -2.9], [0.66, -2.9], [0.66, 2.9], [0.62, 2.9]], 0, 0.66, 0, { hard: 1, r: [0, 0, 90], m: "jelly", n: 34 }); for (const k of [-1, 1]) b.tor(c, 0.64, 0.05, k * 2.9, 0.66, 0, { r: [0, 90, 0], m: "gloss" }); }, { seat: { y: 0.66, in: 1 }, wide: 1 });
def("lamp", 1.15, (b) => { b.lat("#fff3c4", [[0, 1.02], [0.2, 0.98], [0.32, 0.78], [0.3, 0.55], [0.17, 0.33], [0.15, 0.26], [0, 0.26]], 0, 0, 0, { m: "glass" }); b.tube("#ffb02e", [[-0.07, 0.3, 0], [-0.1, 0.62, 0], [-0.03, 0.7, 0], [0.03, 0.6, 0], [0.1, 0.7, 0], [0.07, 0.3, 0]], 0.014, { m: "metal" }); for (let i = 0; i < 4; i++) b.tor("silver", 0.15, 0.028, 0, 0.23 - i * 0.05, 0, { r: [90, 0, 0], m: "metal" }); b.cyl("#2b2f33", 0.06, 0.1, 0.06, 0, 0.03, 0); }, { most: 3, bulb: 0.72 });
def("spring", 1.9, (b, o) => { const p = []; for (let i = 0; i <= 110; i++) { const a = (i / 110) * 6.2832 * 7; p.push([0.24 * Math.cos(a), 0.12 + (i / 110) * 1.6, 0.24 * Math.sin(a)]); } b.tube(tone(o.c, "silver"), p, 0.035, { n: 220, m: "metal", q: 8 }); b.cyl("steel", 0.02, 0.02, 0.2, 0, 1.78, 0, { m: "metal" }); });
def("coil", 1.9, (b, o) => { const p = []; for (let i = 0; i <= 170; i++) { const a = (i / 170) * 6.2832 * 9; p.push([-0.7 + (i / 170) * 1.4, 0.5 + 0.42 * Math.cos(a), 0.42 * Math.sin(a)]); } b.tube(tone(o.c, "#d9803a"), p, 0.04, { n: 300, m: "metal", q: 8 }); for (const k of [-1, 1]) b.tube("#d9803a", [[k * 0.7, 0.92, 0], [k * 0.95, 0.92, 0], [k * 0.95, 0.05, 0]], 0.035, { m: "metal" }); }, { seat: { y: 0.5, in: 1 } });
def("plank", 4.15, (b, o) => b.box(tone(o.c, "#c8954f"), 4.15, 0.2, 0.62, 0, 0.1, 0, { m: o.c ? "satin" : "wood", b: 0.03 }), { seat: { y: 0.2 }, wide: 1, flat: 1 });
def("ring", 1.8, (b, o) => b.tor(tone(o.c, "soft"), 0.9, 0.045, 0, 0.9, 0, { n: 64, m: "gloss" }), { most: 2, hollow: 1, seat: { y: 0.9, in: 1 } });
def("frame", 2.1, (b, o) => { const c = tone(o.c, "#b98b52"), m = o.c ? "satin" : "wood"; for (const k of [-1, 1]) { b.box(c, 0.1, 1.95, 0.34, k * 1.02, 0.97, 0, { m }); b.box(c, 2.14, 0.1, 0.34, 0, 0.97 + k * 0.92, 0, { m }); } }, { most: 3, hollow: 1, seat: { y: 0.1, in: 1 } });
def("angle", 1.8, (b, o) => { const c = tone(o.c, "sun"); b.tube(c, [[1.7, 0.08, 0], [0, 0.08, 0]], 0.055, { hard: 1, n: 1, m: "gloss" }); b.tube(c, [[0, 0.08, 0], [1.5, 1.2, 0]], 0.055, { hard: 1, n: 1, m: "gloss" }); b.sph(c, 0.07, 0, 0.08, 0, { m: "gloss" }); b.put("rose", new T.TorusGeometry(0.55, 0.04, 8, 20, 38 * RAD), 0, 0.08, 0, { m: "gloss" }); });
def("table", 2.6, (b) => { b.box("#b57a43", 2.6, 0.1, 1.2, 0, 0.9, 0, { m: "wood", b: 0.03 }); for (const x of [-1.15, 1.15]) for (const z of [-0.48, 0.48]) b.cyl("#8d5b2e", 0.055, 0.04, 0.86, x, 0.43, z, { m: "wood" }); b.box("#9a6636", 2.3, 0.12, 0.04, 0, 0.79, 0.5, { m: "wood" }); }, { seat: { y: 0.95 }, wide: 1 });
def("stairs", 3, (b, o) => { for (let i = 0; i < 4; i++) { const h = (i + 1) * 0.42; b.box(tone(o.c, "#d8d2c4"), 0.75, h, 1.3, (i - 1.5) * 0.75, h / 2, 0, { m: "stone", b: 0.02 }); b.box("#b9574a", 0.76, 0.02, 0.7, (i - 1.5) * 0.75, h + 0.005, 0, { m: "cloth", b: 0.005 }); } }, { steps: [0.42, 4, 0.75], wide: 1 });
def("magnet", 2, (b) => { for (const [k, c, t] of [[-1, "#e23b4c", "N"], [1, "#3b78e0", "S"]]) { b.box(c, 1, 0.52, 0.46, k * 0.5, 0.26, 0, { m: "gloss", b: 0.03 }); b.sign(words(t, { fg: "#fff", k: 0.9 }), 0.42, 0.42, k * 0.55, 0.26, 0.236, { clear: 1 }); } });
for (const [n, c, t] of [["plate+", "#f04a5e", "+"], ["plate-", "#3d8df2", "−"]]) def(n, 3.2, (b) => { b.box(c, 0.2, 3.2, 1.3, 0, 1.6, 0, { m: "gloss", b: 0.03 }); for (let i = 0; i < 4; i++) { b.sph("#fff", 0.17, 0, 0.42 + i * 0.8, 0.62, { m: "gloss", n: 14 }); b.sign(words(t, { fg: c, k: 1 }), 0.28, 0.28, 0, 0.42 + i * 0.8, 0.8, { clear: 1 }); } });
def("land", 2.5, (b, o) => {
  const P = [[-1.28, -0.28], [-0.84, -0.84], [0.1, -0.76], [0.6, -0.95], [1.28, -0.34], [1.12, 0.4], [0.5, 0.84], [-0.34, 0.72], [-1.06, 0.56]], c = tone(o.c, "leaf");
  b.ext(c, P, 0.24, 0, 0.12, 0, { r: [-90, 0, 0], m: o.c ? "matte" : "grass", soft: 1, b: 0.05 }); b.ext("#a9814f", P, 0.1, 0, 0.0, 0, { r: [-90, 0, 0], m: "sand", soft: 1, b: 0.04, s: [1.04, 1.04, 1] });
  const q = rnd(4); for (let i = 0; i < 7; i++) { const x = -0.8 + q() * 1.6, z = -0.5 + q() * 0.9; b.cyl("#6b4a2c", 0.02, 0.025, 0.1, x, 0.28, z).cyl(o.c ? c : "#3f8f3a", 0, 0.1, 0.26, x, 0.42, z, { m: "matte", n: 8 }); }
}, { seat: { y: 0.24 }, flatmap: 1 });
def("mountain", 3.8, (b, o) => {
  const g = new T.ConeGeometry(1.9, 2.7, 26, 12).toNonIndexed(), p = g.attributes.position, h = (a, y) => Math.sin(a * 3 + y * 2) * 0.16 + Math.sin(a * 7 - y * 5) * 0.09 + Math.sin(a * 13 + y * 9) * 0.05;
  for (let i = 0; i < p.count; i++) { const x = p.getX(i), y = p.getY(i), z = p.getZ(i), r = Math.hypot(x, z), a = Math.atan2(z, x), k = 1 + h(a, y) * (r > 0.01 ? 1 : 0); p.setXYZ(i, x * k, y + h(a * 2, y) * 0.3 * Math.min(1, r), z * k * 0.8); } g.computeVertexNormals();
  b.put(tone(o.c, "#8b7a66"), g, 0, 1.35, 0, { m: "stone", k: 0.4 }); if (!o.c) { const s = new T.ConeGeometry(0.62, 0.86, 22, 4).toNonIndexed(), q = s.attributes.position; for (let i = 0; i < q.count; i++) { const x = q.getX(i), y = q.getY(i), z = q.getZ(i), a = Math.atan2(z, x), r = Math.hypot(x, z); const k = 1 + h(a, y + 0.92) + 0.1; q.setXYZ(i, x * k, y + (y < -0.4 ? Math.sin(a * 6) * 0.13 : 0), z * k * 0.8); if (r < 0) return; } s.computeVertexNormals(); b.put("#f7fbff", s, 0, 2.3, 0, { m: "matte", k: 0 }); }
}, { most: 2, back: 1.4, wide: 1 });

// ---------------------------------------------------------------- life, near by
def("cell", 1.9, (b, o) => {
  const c = tone(o.c, "mint"); b.sph(c, 0.95, 0, 0.95, 0, { m: "jelly", n: 34, s: [1, 0.92, 0.8] }); b.sph("violet", 0.31, -0.13, 0.94, 0.12, { m: "gloss" }).sph("#5b3bb8", 0.12, -0.1, 0.98, 0.35, { m: "gloss" });
  for (const [x, y, z, a] of [[0.42, 1.3, 0.2, 30], [0.5, 0.6, 0.2, -30], [-0.42, 0.5, 0.25, 50], [-0.5, 1.36, 0.1, -40]]) b.cap("#f5892b", 0.075, 0.15, x, y, z, { r: [0, 0, a], m: "gloss" });
  for (let i = 0; i < 3; i++) b.tor("#ef6fa0", 0.3 - i * 0.07, 0.025, 0.26, 0.94, 0.28, { arc: 160, r: [0, 0, -80], n: 16 });
  const q = rnd(3); for (let i = 0; i < 12; i++) { const a = q() * 6.28, r = 0.5 + q() * 0.3; b.sph("sun", 0.03, r * Math.cos(a), 0.95 + r * Math.sin(a) * 0.9, 0.2, { n: 8 }); }
}, { most: 3, keep: 1 });
def("membrane", 3.6, (b, o) => { for (let i = 0; i < 9; i++) for (let k = 0; k < 3; k++) for (const s of [-1, 1]) { b.sph(tone(o.c, "good"), 0.12, s * 0.2, 0.16 + i * 0.41, (k - 1) * 0.36, { m: "gloss", n: 9 }); for (const e of [-1, 1]) b.tube("#ffd98a", [[s * 0.2, 0.16 + i * 0.41 + e * 0.03, (k - 1) * 0.36], [s * 0.08, 0.16 + i * 0.41 + e * 0.05, (k - 1) * 0.36], [0, 0.16 + i * 0.41 + e * 0.03, (k - 1) * 0.36]], 0.018, { n: 3, q: 4 }); } });
def("kidney", 2.7, (b) => { // cut open: the bark outside, the pyramids, the basin; blood comes in red and goes back blue, urine runs down
  const P = [[0.34, 1.02], [0.12, 1.3], [-0.3, 1.36], [-0.68, 1.08], [-0.82, 0.68], [-0.68, 0.28], [-0.3, 0], [0.12, 0.06], [0.34, 0.34], [0.2, 0.52], [0.12, 0.68], [0.2, 0.84]], bean = (k) => P.map(([x, y]) => [(x + 0.2) * k - 0.2, (y - 0.68) * k + 0.68]);
  b.ext("#9e3036", bean(1), 0.4, 0, 0, -0.16, { b: 0.07, m: "gloss", soft: 1 }).ext("#e08a7c", bean(0.9), 0.04, 0, 0, 0.13, { b: 0.012, m: "matte", soft: 1 }).ext("#c9544f", bean(0.76), 0.03, 0, 0, 0.16, { b: 0.01, m: "matte", soft: 1 });
  for (const a of [62, 100, 140, 180, 220, 260, 298]) { const r = (a * Math.PI) / 180, u = [Math.cos(r), Math.sin(r)], x = -0.16 + u[0] * 0.3, y = 0.68 + u[1] * 0.36; b.ext("#8d2430", [[u[0] * 0.17 - u[1] * 0.12, u[1] * 0.17 + u[0] * 0.12], [u[0] * 0.17 + u[1] * 0.12, u[1] * 0.17 - u[0] * 0.12], [-u[0] * 0.12, -u[1] * 0.12]], 0.05, x, y, 0.17, { b: 0.015, m: "gloss" }); }
  b.sph("#ffe0a3", 0.17, -0.05, 0.68, 0.17, { s: [1.2, 1.5, 0.5], m: "gloss" }).tube("#ffcf5c", [[0, 0.66, 0.2], [0.34, 0.6, 0.16], [0.5, 0.3, 0.08], [0.52, -0.05, 0.05]], 0.075, { m: "gloss" });
  b.tube("#e23a4b", [[0.02, 0.84, 0.18], [0.36, 0.9, 0.12], [0.95, 0.94, 0]], 0.075, { m: "gloss" }).tube("#3b63c9", [[0.04, 0.72, 0.12], [0.4, 0.72, 0.06], [0.95, 0.72, 0]], 0.085, { m: "gloss" });
});
def("antibody", 0.8, (b, o) => { const c = tone(o.c, "sun"); b.cap(c, 0.07, 0.3, 0, 0.2, 0, { m: "gloss" }); for (const k of [-1, 1]) { b.cap(c, 0.07, 0.3, k * 0.14, 0.52, 0, { r: [0, 0, -k * 38], m: "gloss" }); b.cap("orange", 0.05, 0.12, k * 0.27, 0.56, 0, { r: [0, 0, -k * 38], m: "gloss" }); } }, { most: 6 });
def("leaf", 2.1, (b, o) => {
  const c = tone(o.c, "#4faf3c"), P = []; for (let i = 0; i <= 14; i++) P.push([-1 + i / 7, 0.46 * Math.sin((Math.PI * i) / 14) ** 0.8]); for (let i = 13; i > 0; i--) P.push([-1 + i / 7, -0.46 * Math.sin((Math.PI * i) / 14) ** 0.8]);
  b.ext(c, P, 0.07, 0, 0.5, 0, { b: 0.03, m: "gloss" }); b.tube("#bfe89a", [[-1.25, 0.46, 0.05], [0, 0.52, 0.06], [0.95, 0.5, 0.05]], 0.022); for (let i = -3; i < 3; i++) for (const k of [-1, 1]) { const x = i * 0.25 + 0.02, e = k * 0.4 * Math.sin((Math.PI * (x + 0.24 + 1)) / 2) ** 0.8; b.tube("#a8da84", [[x, 0.5, 0.055], [x + 0.13, 0.5 + e * 0.5, 0.052], [x + 0.24, 0.5 + e * 0.95, 0.045]], 0.01, { n: 6, q: 5 }); }
}, { upright: 1 });

// ---------------------------------------------------------------- flags
const F = { red: "#ce1126", white: "#ffffff", black: "#111318", green: "#007a3d", blue: "#1f4fa8", yellow: "#ffd100", orange: "#ff8a1f" };
const FLAGS = { EG: "-red white black", FR: "|blue white red", DE: "-black red yellow", IT: "|green white red", RU: "-white blue red", YE: "-red white black", SY: "-green white black", IQ: "-red white black", NL: "-red white blue", AT: "-red white red", BE: "|black yellow red", IE: "|green white orange", LY: "-red black green", SD: "-red white black", PS: "-black white green", JO: "-black white green", KW: "-green white red", AE: "-green white black", ET: "-green yellow red", HU: "-red white green", IN: "-orange white green", GB: "+", TR: "*red white", TN: "*red white", DZ: "*green white", PK: "*green white", SA: "=green white", JP: "owhite red", CN: "ored yellow", MA: "ored green", US: "u", ES: "-red yellow red", PL: "-white red", GR: "-blue white blue white blue", IL: "-white blue white blue white" };
export const flagOf = (e) => { const a = [...e].map((c) => c.codePointAt(0) - 0x1f1e6); return a.length === 2 && a.every((x) => x >= 0 && x < 26) ? String.fromCharCode(...a.map((x) => x + 65)) : ""; };
export const FLAGPAINT = (code) => (g, w, h) => {
  const s = FLAGS[code] || "-white", how = s[0], c = s.slice(1).split(" ").map((x) => F[x]), n = c.length;
  if (how === "-") c.forEach((x, i) => { g.fillStyle = x; g.fillRect(0, (h / n) * i, w, h / n + 1); });
  else if (how === "|") c.forEach((x, i) => { g.fillStyle = x; g.fillRect((w / n) * i, 0, w / n + 1, h); });
  else if (how === "+") { g.fillStyle = "#1f3f8f"; g.fillRect(0, 0, w, h); for (const [x, k] of [["#fff", 0.2], ["#ce1126", 0.08]]) { g.strokeStyle = x; g.lineWidth = h * k; g.beginPath(); g.moveTo(0, 0); g.lineTo(w, h); g.moveTo(w, 0); g.lineTo(0, h); g.stroke(); } for (const [x, k] of [["#fff", 0.34], ["#ce1126", 0.2]]) { g.fillStyle = x; g.fillRect(0, h / 2 - (h * k) / 2, w, h * k); g.fillRect(w / 2 - (h * k) / 2, 0, h * k, h); } }
  else if (how === "u") { for (let i = 0; i < 13; i++) { g.fillStyle = i % 2 ? "#fff" : "#b22234"; g.fillRect(0, (h / 13) * i, w, h / 13 + 1); } g.fillStyle = "#3c3b6e"; g.fillRect(0, 0, w * 0.42, (h * 7) / 13); g.fillStyle = "#fff"; for (let i = 0; i < 24; i++) g.fillRect(w * (0.03 + (i % 6) * 0.066), h * (0.05 + (i / 6 | 0) * 0.125), w * 0.02, w * 0.02); }
  else { g.fillStyle = c[0]; g.fillRect(0, 0, w, h); g.fillStyle = c[1]; if (how === "*") { g.beginPath(); g.arc(w * 0.45, h / 2, h * 0.28, 0, 7); g.fill(); g.fillStyle = c[0]; g.beginPath(); g.arc(w * 0.51, h / 2, h * 0.225, 0, 7); g.fill(); g.fillStyle = c[1]; dstar(g, w * 0.6, h / 2, h * 0.12); } else if (how === "=") { g.font = `700 ${h * 0.24}px serif`; g.textAlign = "center"; g.fillText("لا إله إلا الله محمد رسول الله", w / 2, h * 0.5, w * 0.8); g.fillRect(w * 0.25, h * 0.66, w * 0.5, h * 0.045); } else if (code === "CN") { dstar(g, w * 0.17, h * 0.27, h * 0.17); for (const [x, y] of [[0.34, 0.1], [0.41, 0.2], [0.41, 0.34], [0.34, 0.44]]) dstar(g, w * x, h * y, h * 0.055); } else if (code === "MA") { g.strokeStyle = c[1]; g.lineWidth = h * 0.04; dstar(g, w / 2, h / 2, h * 0.26); } else { g.beginPath(); g.arc(w / 2, h / 2, h * 0.3, 0, 7); g.fill(); } }
  if (code === "EG") { g.fillStyle = "#c9a227"; g.beginPath(); g.moveTo(w / 2, h * 0.37); g.lineTo(w * 0.56, h * 0.45); g.lineTo(w * 0.53, h * 0.62); g.lineTo(w * 0.47, h * 0.62); g.lineTo(w * 0.44, h * 0.45); g.fill(); }
  if (code === "SY" || code === "IQ") for (const k of code === "IQ" ? [] : [-0.12, 0.12]) { g.fillStyle = "#007a3d"; dstar(g, w * (0.5 + k), h / 2, h * 0.11); }
  if (code === "PS" || code === "JO" || code === "SD") { g.fillStyle = code === "SD" ? F.green : F.red; g.beginPath(); g.moveTo(0, 0); g.lineTo(w * 0.4, h / 2); g.lineTo(0, h); g.fill(); }
  if (code === "KW") { g.fillStyle = F.black; g.beginPath(); g.moveTo(0, 0); g.lineTo(w * 0.25, h / 3); g.lineTo(w * 0.25, (h * 2) / 3); g.lineTo(0, h); g.fill(); } if (code === "AE") { g.fillStyle = F.red; g.fillRect(0, 0, w * 0.25, h); }
  if (code === "IL") { g.strokeStyle = "#1f4fa8"; g.lineWidth = h * 0.03; for (const k of [0, Math.PI]) { g.beginPath(); for (let i = 0; i < 4; i++) { const a = -Math.PI / 2 + k + (i * 2 * Math.PI) / 3; g.lineTo(w / 2 + Math.cos(a) * h * 0.15, h / 2 + Math.sin(a) * h * 0.15); } g.stroke(); } }
};
function dstar(g, x, y, r) { g.beginPath(); star(5, r, r * 0.42).forEach(([a, b], i) => (i ? g.lineTo(x + a, y - b) : g.moveTo(x + a, y - b))); g.closePath(); g.fill(); }
export function flag(b, paint, o = {}) {
  b.cyl("silver", 0.03, 0.035, 2.1, 0, 1.05, 0, { m: "metal" }).sph("gold", 0.06, 0, 2.13, 0, { m: "metal" }).cyl("#6f7d86", 0.18, 0.22, 0.08, 0, 0.04, 0, { m: "dull" });
  const c = document.createElement("canvas"); c.width = 384; c.height = 256; paint(c.getContext("2d"), 384, 256); const t = new T.CanvasTexture(c); t.colorSpace = T.SRGBColorSpace; t.anisotropy = 4;
  const g = new T.PlaneGeometry(1.35, 0.9, 24, 6), m = new T.Mesh(g, new T.MeshStandardMaterial({ map: t, side: T.DoubleSide, roughness: 0.75 })), base = g.attributes.position.array.slice();
  m.position.set(0.71, 1.62, 0); m.castShadow = true; m.userData.own = true; b.root.add(m);
  b.tick = (time) => { const p = g.attributes.position; for (let i = 0; i < p.count; i++) { const x = base[i * 3] + 0.675; p.setZ(i, Math.sin(x * 4.2 - time * 4.5) * 0.085 * Math.min(1, x * 1.6)); } p.needsUpdate = true; g.computeVertexNormals(); };
}

// ---------------------------------------------------------------- one picture for what nobody has modelled: a thick cut-out that stands
function standee(b, look) {
  const N = 256, c = document.createElement("canvas"); c.width = c.height = N; const g = c.getContext("2d"); g.textAlign = "center"; g.textBaseline = "middle"; g.font = `${N * 0.74}px 'Segoe UI Emoji','Noto Color Emoji','Apple Color Emoji',sans-serif`; g.fillText(look, N / 2, N * 0.54);
  const t = new T.CanvasTexture(c); t.colorSpace = T.SRGBColorSpace;
  for (let i = 0; i < 7; i++) { const m = new T.Mesh(new T.PlaneGeometry(1.2, 1.2), new T.MeshStandardMaterial({ map: t, alphaTest: 0.5, side: T.DoubleSide, roughness: 0.4, color: i === 6 || i === 0 ? "#ffffff" : "#9aa7ab" })); m.position.set(0, 0.58, (i - 3) * 0.022); m.castShadow = i === 3; m.userData.own = true; b.root.add(m); }
}

export const DRAWN = new Set([...SHELF.keys(), "card"]); // these keep the exact measures of the picture they are part of
const BOX = new T.Box3(), SZ = V(), CN = V();
const KEPT = new Map();
/** Built once, then copied: the copies share their shapes. (What moves its own points, a flag or a globe, is built each time.) */
export function make(look, o = {}) {
  const key = [look, o.c, o.size].join("|"); let m = KEPT.get(key);
  if (!m) { m = build(look, o); if (m.pose || m.tick) return m; KEPT.set(key, m); }
  const obj = m.obj.clone(true), parts = {}; obj.traverse((x) => { if (x.name) parts[x.name] = x; }); return { ...m, obj, turn: obj.children[0], parts };
}
export const forget = () => { for (const m of KEPT.values()) m.obj.traverse((x) => { x.geometry?.dispose(); if (x.userData.own) { x.material.map?.dispose(); x.material.dispose(); } }); KEPT.clear(); };
/** Everything the stage can show -> { obj, w, h, d, parts, ... }. obj stands with its foot at 0 and turns round its own middle. */
function build(look, o = {}) {
  const bare = String(look).replace(/\ufe0f/g, ""), [base, ...rest] = String(look).split(":"), arg = rest.join(":");
  let size = { small: 0.66, big: 1.4, huge: 1.8 }[o.size] || 1;
  if (FOLK[bare] || look === "person") { const p = person(FOLK[bare] || FOLK["🧑"] || FOLK["👦"], look === "person" ? PAL[tone(o.c, "brand")] || tone(o.c, "brand") : o.c ? PAL[tone(o.c)] || tone(o.c) : 0); const k = { small: 0.8, big: 1.15, huge: 1.25 }[o.size] || 1; if (k !== 1) { p.obj.children[0].scale.multiplyScalar(k); p.scale *= k; p.h *= k; p.w *= k; } return { ...p, info: { most: 6 } }; }
  const b = new Builder(); let info = SHELF.get(bare) || SHELF.get(base), want = info?.size, fg = flagOf(bare);
  if (base === "card" && arg) {
    const t = arg.replace(/_/g, " "), c = tone(o.c, "brand"), w = Math.max(1.05, Math.min(4.6, 0.42 + t.length * 0.27)), h = 0.95; b.box(c, w, h, 0.14, 0, h / 2, 0, { b: 0.06, m: "gloss", k: 0.05 }); b.sign(words(t, { fg: inkOn(c), k: 0.62 }), w * 0.96, h * 0.92, 0, h / 2, 0.073, { clear: 1 }); info = { size: Math.max(w, h), card: 1, upright: 1 }; want = info.size;
  } else if (base === "atom" && arg) { atomBall(b, arg, 0, 0.45, 0, 1.6); info = { size: atomR(arg) * 3.2, most: 6 }; want = info.size; }
  else if (base === "molecule" && arg) { drawMolecule(b, arg); info = { size: 0, most: 6 }; want = 0; }
  else if (fg) { flag(b, FLAGPAINT(fg)); info = { size: 2.16, flag: 1 }; want = 2.16; }
  else if (info) info.make(b, { ...o, arg });
  else { standee(b, look); info = { size: 1.15, upright: 1 }; want = 1.15; }
  if (DRAWN.has(base)) size = { small: 0.65, big: 1.55, huge: 2.1 }[o.size] || 1; else if (want * size > 4.4) size = Math.max(1, 4.4 / want);
  const g = b.done(); BOX.setFromObject(g, true); BOX.getSize(SZ); BOX.getCenter(CN);
  const k = (want ? want / Math.max(SZ.x, SZ.y, 0.01) : 1) * size, hold = new T.Group(), turn = new T.Group();
  g.position.set(-CN.x * k, -BOX.min.y * k, -CN.z * k); g.scale.setScalar(k); turn.add(g); hold.add(turn);
  return { obj: hold, turn, w: SZ.x * k, h: SZ.y * k, d: SZ.z * k, k, parts: b.parts, P: null, info: info || {}, tick: b.tick, level: info?.level ? info.level : 0 };
}
/** n of them together. */
export function many(look, n, o) {
  const one = make(look, o); n = Math.min(Math.max(n | 0, 1), one.info.most || 8); if (n === 1) return one;
  const hold = new T.Group(), all = [one]; for (let i = 1; i < n; i++) all.push(make(look, o));
  const s = one.person ? 1 : n <= 4 ? 0.86 : 0.74, per = Math.min(n, n <= 3 ? 3 : n <= 4 ? (one.person ? 4 : 2) : n <= 8 ? 4 : n <= 10 ? 5 : 6), rows = Math.ceil(n / per), gx = Math.max(one.w, 0.16) * s * (one.info.tiny ? 1.45 : one.person ? 1.05 : 1.12), flat = o.flat, gy = one.h * s * 1.16, gz = Math.max(one.d, 0.16) * s * 1.2;
  all.forEach((a, i) => { const r = (i / per) | 0, here = Math.min(per, n - r * per), c = i % per; a.home = [(c - (here - 1) / 2) * gx + (one.person ? (r % 2) * gx * 0.4 : 0), flat ? (rows - 1 - r) * gy : 0, flat ? 0 : -r * Math.max(gz, one.person ? 0.75 : gz) + (rows - 1) * gz * 0.5]; a.obj.position.set(...a.home); a.obj.scale.multiplyScalar(s); hold.add(a.obj); });
  return { ...one, obj: hold, turn: null, all, w: (per - 1) * gx + one.w * s, h: flat ? (rows - 1) * gy + one.h * s : one.h * s, d: flat ? one.d * s : (rows - 1) * gz + one.d * s, P: null };
}
