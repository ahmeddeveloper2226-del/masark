// Where a film happens: fifteen sets, each with its light, its air and its ground.
import { Builder, RAD, T, V, col, glowTex, mat, picture, rnd } from "./kit.js";
import { make, words } from "./models.js";
import { globe } from "./things.js";

const sky = (stops) => { const m = new T.Mesh(new T.SphereGeometry(60, 24, 16), new T.MeshBasicMaterial({ side: T.BackSide, fog: false, depthWrite: false, map: picture("sky" + stops.join(), 8, 256, (g, w, h) => { const s = g.createLinearGradient(0, 0, 0, h); stops.forEach(([k, c]) => s.addColorStop(k, c)); g.fillStyle = s; g.fillRect(0, 0, w, h); }, false) })); m.renderOrder = -10; m.frustumCulled = false; return m; };
const DAY = [[0, "#3f97dd"], [0.36, "#8accf2"], [0.5, "#e4f5fb"], [0.52, "#dcebe6"], [1, "#b9cbbf"]];
const flat = (b, c, fin, w, d, x = 0, z = 0, y = 0, u = 1) => { const g = new T.PlaneGeometry(w, d); g.rotateX(-Math.PI / 2); return b.put(c, g, x, y, z, { m: fin, k: 0, u }); };
const back = (b, c, fin, w, h, z, y = 0, x = 0, u = 1) => b.put(c, new T.PlaneGeometry(w, h), x, y + h / 2, z, { m: fin, k: 0.06, u });
const put = (g, look, x, y, z, s = 1, ry = 0, o = {}) => { const a = make(look, o); a.obj.position.set(x, y, z); a.obj.scale.setScalar(s); a.obj.rotation.y = ry * RAD; g.add(a.obj); return a; };
const clouds = (g, list) => { const all = list.map(([x, y, z, s]) => put(g, "☁️", x, y, z, s)); return (t) => all.forEach((c, i) => { c.obj.position.x = list[i][0] + Math.sin(t * 0.08 + i * 2) * 0.8; }); };

function house(b, x, w, h, z, c, seed, shop) {
  const q = rnd(seed); b.box(c, w, h, 2, x, h / 2, z - 1, { m: "plaster", b: 0.02 }).box("#d9cbb2", w + 0.12, 0.14, 2.1, x, h + 0.04, z - 1, { b: 0.02 });
  const n = Math.max(2, Math.round(w / 1.1)), y0 = shop ? 1.9 : 0.9;
  for (let y = y0; y < h - 0.6; y += 1.25) for (let i = 0; i < n; i++) { const X = x + (i - (n - 1) / 2) * (w / n), lit = q(); b.box("#f6efe0", 0.5, 0.74, 0.06, X, y + 0.1, z, { b: 0.008 }).box(lit > 0.75 ? "#ffe3a0" : "#5d8ea6", 0.4, 0.64, 0.07, X, y + 0.1, z + 0.006, { m: "gloss", b: 0.004 }); if (q() > 0.45) b.box("#c9b796", 0.72, 0.07, 0.34, X, y - 0.32, z + 0.16, { b: 0.004 }).box(["#3b6e66", "#7c5a3a", "#8a3b34"][(q() * 3) | 0], 0.72, 0.24, 0.03, X, y - 0.18, z + 0.32, { b: 0.004 }); }
  if (shop) { b.box("#2d3f49", w * 0.8, 1.05, 0.06, x, 0.62, z, { m: "gloss", b: 0.004 }).box(shop, w * 0.92, 0.3, 0.12, x, 1.38, z + 0.05, { b: 0.02 }); for (let i = 0; i < 6; i++) b.box(i % 2 ? "#fff8ea" : shop, w * 0.152, 0.03, 0.5, x + (i - 2.5) * w * 0.153, 1.13, z + 0.26, { r: [26, 0, 0], b: 0.002, m: "cloth" }); }
}
const PLACE = {
  street(g) {
    const b = new Builder(); flat(b, "#62686e", "road", 60, 5.4, 0, 1.5, 0); flat(b, "#c9c3b6", "stone", 60, 3.4, 0, -2.9, 0.1); b.box("#ded8ca", 60, 0.14, 0.18, 0, 0.05, -1.2, { b: 0.01 }); flat(b, "#c9c3b6", "stone", 60, 8, 0, 8.2, 0.01);
    for (let i = -12; i < 13; i++) b.box("#f5f3ea", 1.1, 0.012, 0.13, i * 2.2, 0.006, 1.7, { b: 0.001 });
    [[-13.4, 4.2, 6.4, "#e3c79a", "#2f8f86"], [-9.3, 3.6, 5.2, "#cfa57c", 0], [-5.3, 4, 7.2, "#ead8b5", "#c9543f"], [-1.1, 4, 5.6, "#d8b48a", "#2f6fb0"], [3, 3.8, 6.7, "#e8d3ae", 0], [7, 3.8, 5.1, "#c99c74", "#d9952b"], [11, 4, 6.9, "#e3c79a", "#7a4fa0"]].forEach(([x, w, h, c, s], i) => house(b, x, w, h, -4.6, c, i + 3, s));
    for (const x of [-7.3, 7.6]) b.cyl("#39444c", 0.05, 0.08, 3.5, x, 1.8, -1.6).tube("#39444c", [[x, 3.5, -1.6], [x, 3.75, -1.4], [x, 3.72, -0.9]], 0.035).box("#fff0c0", 0.2, 0.07, 0.4, x, 3.68, -0.8, { m: "glow" });
    g.add(b.done()); put(g, "🌳", -3.35, 0.1, -3.3, 1.05); put(g, "🌳", 5.1, 0.1, -3.3, 1.1, 60);
    return { sky: DAY, tick: clouds(g, [[-7, 8.4, -13, 1.6], [6, 9.4, -14, 2]]) };
  },
  home(g) {
    const b = new Builder(); flat(b, "#c08a55", "wood", 30, 12, 0, 1, 0, 0.8); for (let i = 0; i < 16; i++) b.box("#8f6238", 30, 0.004, 0.018, 0, 0.003, -3.6 + i * 0.55, { b: 0.0005 }); back(b, "#e9dcc3", "plaster", 30, 6, -3.7); b.box("#fffaf0", 30, 0.2, 0.06, 0, 0.1, -3.66, { b: 0.01 });
    b.cyl("#2f8f86", 3.6, 3.6, 0.03, 0, 0.012, 0.6, { n: 60, m: "cloth", s: [1.25, 1, 0.55] }).tor("#f1e3bd", 3.2, 0.05, 0, 0.022, 0.6, { r: [90, 0, 0], s: [1.25, 0.55, 0.3], n: 60, m: "cloth" });
    b.box("#ffffff", 2.5, 2.2, 0.12, 3.6, 3, -3.65, { b: 0.03 }).box("#a9dcf5", 2.24, 1.94, 0.13, 3.6, 3, -3.645, { m: "glow", b: 0.01 }).box("#fff", 0.09, 2, 0.16, 3.6, 3, -3.64, { b: 0.01 }).box("#fff", 2.3, 0.09, 0.16, 3.6, 3, -3.64, { b: 0.01 }); for (const k of [-1, 1]) for (let i = 0; i < 5; i++) b.cyl("#d98a5a", 0.09, 0.11, 2.9, 3.6 + k * (1.32 + i * 0.13), 2.85, -3.5, { m: "cloth", n: 10 }); b.cyl("#8c5a34", 0.035, 0.035, 4.4, 3.6, 4.32, -3.5, { r: [0, 0, 90] });
    b.box("#3f7f8c", 3, 0.5, 1, -3.7, 0.42, -2.8, { b: 0.14, m: "cloth" }).box("#3f7f8c", 3, 0.95, 0.36, -3.7, 0.95, -3.2, { b: 0.14, m: "cloth" }); for (const k of [-1, 1]) b.box("#37707c", 0.36, 0.75, 1, -3.7 + k * 1.5, 0.55, -2.8, { b: 0.13, m: "cloth" }).box("#e9b949", 0.6, 0.55, 0.2, -3.7 + k * 0.85, 0.95, -2.85, { b: 0.09, m: "cloth", r: [-14, 0, k * 6] });
    b.box("#8c5a34", 1.5, 1.05, 0.06, -3.7, 3.1, -3.66, { m: "wood" }).box("#f2d79b", 1.32, 0.87, 0.07, -3.7, 3.1, -3.655, { b: 0.005 }).ext("#d59a4a", [[-0.5, 0], [0, 0.55], [0.5, 0]], 0.02, -3.85, 2.75, -3.6, { b: 0.002 }).sph("#e8553c", 0.12, -3.25, 3.3, -3.62, { s: [1, 1, 0.2] });
    b.cyl("#8c5a34", 0.03, 0.03, 2, 6.2, 1, -2.9).cyl("#f7dfae", 0.24, 0.42, 0.5, 6.2, 2.15, -2.9, { m: "glow" }); g.add(b.done()); put(g, "🪴", -6.4, 0, -2.8, 1.3);
    return { sky: [[0, "#efe3ca"], [1, "#d9c6a2"]], room: 1 };
  },
  kitchen(g, o) {
    const b = new Builder(); flat(b, "#dfe6e6", "stone", 30, 12, 0, 1, 0); back(b, "#f3ecdc", "plaster", 30, 6, -3.7);
    for (let i = -14; i < 15; i++) for (let j = 0; j < 4; j++) b.box((i + j) % 2 ? "#8fd0c8" : "#eaf6f3", 0.47, 0.35, 0.03, i * 0.49, 1.35 + j * 0.37, -3.68, { b: 0.004, m: "gloss" });
    for (let i = -7; i < 8; i++) { if (i === 2 || i === 3) continue; b.box("#2f8f86", 0.95, 1, 0.8, i * 1, 0.5, -3.2, { b: 0.02 }).box("silver", 0.26, 0.035, 0.04, i * 1, 0.82, -2.78, { m: "metal", b: 0.005 }); } b.box("#f4efe6", 15.4, 0.1, 0.95, 0, 1.05, -3.18, { m: "stone", b: 0.02 });
    for (const i of [-6, -5, -4, -1, 0, 5, 6]) b.box("#2f8f86", 0.95, 1.25, 0.45, i, 3.65, -3.45, { b: 0.02 }).box("silver", 0.035, 0.26, 0.04, i + 0.34, 3.25, -3.21, { m: "metal", b: 0.005 });
    b.box("#e9edef", 1.9, 1.12, 0.86, 2.5, 0.56, -3.15, { b: 0.03, m: "gloss" }).box("#23292e", 1.4, 0.55, 0.03, 2.5, 0.5, -2.71, { m: "gloss" }).box("#dfe5e8", 1.9, 0.28, 0.6, 2.5, 3.6, -3.4, { b: 0.04, m: "dull" }).box("#dfe5e8", 0.7, 1.6, 0.4, 2.5, 4.5, -3.45, { m: "dull" }); for (let i = 0; i < 4; i++) b.cyl("#23292e", 0.05, 0.05, 0.05, 1.95 + i * 0.36, 1, -2.7, { r: [90, 0, 0] });
    b.box("#eef2f4", 1.3, 3, 1, -8.2, 1.5, -3.1, { b: 0.06, m: "gloss" }); if (!o.bare) { b.box("#c08a55", 13, 0.13, 1.7, 0, 0.88, 0.1, { m: "wood", b: 0.03 }).box("#f3ecdc", 12.4, 0.82, 1.3, 0, 0.41, 0.05, { b: 0.02 }); for (let i = -5; i < 6; i++) b.box("#dfd3bb", 1.0, 0.62, 0.03, i * 1.12, 0.42, 0.7, { b: 0.01 }); }
    g.add(b.done()); return { sky: [[0, "#f3ecdc"], [1, "#dcd3c0"]], room: 1, top: o.bare ? 0 : 0.945 };
  },
  class(g) {
    const b = new Builder(); flat(b, "#d3c3a4", "stone", 30, 12, 0, 1, 0); back(b, "#e6eee6", "plaster", 30, 6, -3.7); b.box("#4aa597", 30, 1.2, 0.03, 0, 0.6, -3.68, { b: 0.004 });
    b.box("#8c5a34", 7.4, 2.7, 0.08, 0, 2.95, -3.66, { m: "wood" }).box("#1f5d4a", 7.1, 2.4, 0.09, 0, 2.95, -3.65, { m: "matte", b: 0.004 }).box("#8c5a34", 7.1, 0.07, 0.2, 0, 1.68, -3.55, { m: "wood" }).box("#fff", 0.3, 0.05, 0.05, 1.8, 1.74, -3.52).box("#ffd34d", 0.2, 0.05, 0.05, 2.2, 1.74, -3.52).box("#3b4a55", 0.42, 0.11, 0.13, -2, 1.77, -3.52);
    for (const x of [-7.4, 7.4]) b.box("#fff", 2, 2.4, 0.1, x, 3, -3.66, { b: 0.02 }).box("#a9dcf5", 1.8, 2.2, 0.11, x, 3, -3.655, { m: "glow", b: 0.004 }).box("#fff", 0.08, 2.2, 0.14, x, 3, -3.65, { b: 0.004 }).box("#fff", 1.8, 0.08, 0.14, x, 3, -3.65, { b: 0.004 });
    for (const x of [-5.2, 5.2]) { b.box("#b57a43", 1.5, 0.08, 0.7, x, 0.95, -2.5, { m: "wood" }).box("#b57a43", 1.4, 0.4, 0.05, x, 0.72, -2.2, { m: "wood" }); for (const k of [-1, 1]) for (const z of [-2.75, -2.25]) b.cyl("#4b5760", 0.03, 0.03, 0.92, x + k * 0.66, 0.46, z); }
    g.add(b.done()); put(g, "🕐", 4.6, 3.7, -3.6, 0.7); put(g, "📚", -5.4, 0.99, -2.5, 0.55); put(g, "🌐", 5.3, 0.99, -2.5, 0.5); return { sky: [[0, "#e6eee6"], [1, "#cfc2a6"]], room: 1 };
  },
  field(g) {
    const b = new Builder(), q = rnd(5); flat(b, "#7cbf4d", "grass", 90, 60, 0, -8, 0, 0.7); for (const [x, z, r, c] of [[-14, -24, 13, "#6fb24a"], [6, -28, 17, "#79bb50"], [24, -23, 12, "#66a945"]]) b.sph(c, r, x, -r * 0.72, z, { m: "grass", n: 34 });
    for (let i = 0; i < 90; i++) { const x = -11 + q() * 22, z = -5 + q() * 9.5; for (let k = 0; k < 3; k++) b.cyl("#5a9e36", 0.001, 0.014, 0.2 + q() * 0.14, x + k * 0.05, 0.1, z, { r: [q() * 24 - 12, 0, q() * 30 - 15], n: 4, k: 0 }); if (i % 6 === 0) b.sph(["#ffd34d", "#ffffff", "#f58ab8"][(i / 6) % 3 | 0], 0.055, x, 0.27, z, { n: 7, s: [1, 0.6, 1] }); }
    for (let i = -8; i < 9; i++) b.box("#b98a58", 0.11, 0.85, 0.09, i * 1.5, 0.42, -4.6, { m: "wood", b: 0.02 }); for (const y of [0.35, 0.64]) b.box("#c79a68", 26, 0.09, 0.05, 0, y, -4.53, { m: "wood", b: 0.01 });
    g.add(b.done()); [[-7.6, -7, 1.3], [7.2, -7.6, 1.45], [10.4, -9.5, 1.5], [-11, -10, 1.5]].forEach(([x, z, s], i) => put(g, "🌳", x, 0, z, s, i * 70)); return { sky: DAY, tick: clouds(g, [[-6, 6.6, -14, 1.7], [4, 8, -16, 2.2], [12, 6.8, -15, 1.5]]) };
  },
  desert(g) {
    const b = new Builder(); flat(b, "#e6c184", "sand", 120, 70, 0, -10, 0, 0.6); for (const [x, z, r, s] of [[-9, -9, 5, 0.18], [9, -11, 7, 0.2], [0, -15, 9, 0.16], [-20, -18, 12, 0.2]]) b.sph("#e3bb7a", r, x, -0.1, z, { m: "sand", s: [1.6, s, 1], n: 30, u: 0.6 });
    for (const [x, z, s] of [[-6.5, -20, 6.4], [2.4, -25, 5.6], [8.8, -22, 3.6]]) { const p = new T.ConeGeometry(s * 0.95, s * 1.08, 4, 1); b.put("#cf9f5e", p, x, s * 0.54, z, { r: [0, 45, 0], m: "brick", k: 0.2, u: 0.9 }); }
    g.add(b.done()); put(g, "🌴", 6.8, 0, -4.2, 1.15); put(g, "🌴", 7.7, 0, -4.8, 0.9, 120); put(g, "🪨", -6.4, 0, -3, 1.1); return { sky: [[0, "#4a9fdc"], [0.38, "#a9d8ee"], [0.5, "#fdf0d2"], [0.52, "#ecd3a0"], [1, "#d9b87a"]], warm: 1 };
  },
  lab(g, o) {
    const b = new Builder(), q = rnd(6); flat(b, "#cbd8dc", "stone", 30, 12, 0, 1, 0); back(b, "#e7f0f2", "plaster", 30, 6, -3.7); b.box("#5d7fae", 30, 0.16, 0.03, 0, 2.05, -3.68, { b: 0.004 }).box("#ffffff", 13, 0.1, 0.9, 0, 1.0, -3.2, { b: 0.02 }); for (let i = -6; i < 7; i++) b.box("#7fa0c4", 0.96, 0.92, 0.8, i, 0.48, -3.2, { b: 0.02 }).box("silver", 0.22, 0.03, 0.04, i, 0.78, -2.78, { m: "metal", b: 0.004 });
    for (const y of [2.55, 3.35]) b.box("#a8703f", 5, 0.07, 0.42, -3.4, y, -3.45, { m: "wood", b: 0.01 }); const C = ["#3d9df2", "#f4576a", "#2fbf7f", "#ffc23d", "#8f6df2"];
    for (let i = 0; i < 14; i++) { const x = -5.6 + (i % 7) * 0.72, y = i < 7 ? 2.59 : 3.39, c = C[i % 5]; if (i % 3) b.lat("#e6f5f8", [[0.17, 0], [0.18, 0.05], [0.06, 0.3], [0.06, 0.42]], x, y, -3.4, { m: "glass" }).cyl(c, 0.12, 0.17, 0.13, x, y + 0.08, -3.4); else b.cyl(c, 0.13, 0.13, 0.36, x, y + 0.18, -3.4, { m: "gloss" }).cyl("#23292e", 0.08, 0.08, 0.08, x, y + 0.4, -3.4); }
    b.box("#fff", 3.4, 1.8, 0.05, 3.7, 3.15, -3.67, { b: 0.01 }); const P = ["H", "He", "Li", "C", "N", "O", "F", "Na", "Cl"]; for (let r = 0; r < 5; r++) for (let c = 0; c < 9; c++) if (!(r === 0 && c > 0 && c < 8) && !(r === 1 && c > 1 && c < 4)) b.box(C[(c * 2 + r) % 5], 0.31, 0.27, 0.03, 2.35 + c * 0.34, 3.8 - r * 0.32, -3.63, { b: 0.004 });
    if (!o.bare) b.box("#f4f8f9", 13, 0.13, 1.7, 0, 0.88, 0.1, { b: 0.04, m: "gloss" }).box("#7fa0c4", 12.4, 0.82, 1.3, 0, 0.41, 0.05, { b: 0.02 }); g.add(b.done()); return { sky: [[0, "#e7f0f2"], [1, "#c5d2d6"]], room: 1, top: o.bare ? 0 : 0.945 };
  },
  hall(g) {
    const b = new Builder(); flat(b, "#d8c7a3", "stone", 40, 16, 0, 0, 0); for (let i = -9; i < 10; i++) for (let j = 0; j < 4; j++) if ((i + j) % 2) flat(b, "#b99a68", "stone", 1.4, 1.4, i * 1.4, -3.6 + j * 1.4 + 0.7, 0.004); b.box("#9c2f35", 3.2, 0.03, 12, 0, 0.018, 1, { m: "cloth", b: 0.005 }).box("#d9a441", 0.12, 0.034, 12, -1.45, 0.019, 1, { b: 0.002 }).box("#d9a441", 0.12, 0.034, 12, 1.45, 0.019, 1, { b: 0.002 }); back(b, "#cdb488", "stone", 40, 9, -5.4);
    for (const x of [-9, -6.2, -3.4, 3.4, 6.2, 9]) { b.cyl("#eadcbb", 0.34, 0.4, 4.6, x, 2.6, -3.9, { m: "stone", n: 18 }).box("#dcc99f", 1.05, 0.3, 1.05, x, 0.15, -3.9, { m: "stone", b: 0.03 }).box("#dcc99f", 1.05, 0.26, 1.05, x, 5, -3.9, { m: "stone", b: 0.03 }); } for (const x of [-7.6, -4.8, 0, 4.8, 7.6]) { const r = x ? 1.05 : 3.05; b.tor("#eadcbb", r, 0.2, x, 5.1, -3.9, { arc: 180, m: "stone", n: 30 }); } for (const x of [-4.8, 4.8]) b.box("#9c2f35", 1.1, 2.9, 0.05, x, 3.1, -5.3, { m: "cloth" }).cyl("#d9a441", 0.28, 0.28, 0.06, x, 3.5, -5.26, { r: [90, 0, 0], m: "metal" });
    g.add(b.done()); return { sky: [[0, "#8c7345"], [1, "#d8c7a3"]], room: 1, warm: 1 };
  },
  sea(g) {
    const S = 1.64, b = new Builder(); flat(b, "#dcc48e", "sand", 40, 14, 0, -4, 0); const q = rnd(8); for (let i = 0; i < 18; i++) { const x = -9 + q() * 18, z = -4 + q() * 4.4, c = ["#f4576a", "#ff9d3c", "#8f6df2", "#5fbf3a"][i % 4]; if (i % 2) for (let k = 0; k < 4; k++) b.tube(c, [[x, 0, z], [x + (k - 1.5) * 0.09, 0.2, z], [x + (k - 1.5) * 0.17, 0.42 + q() * 0.14, z]], 0.035, { q: 6, n: 6 }); else b.sph("#8d8a84", 0.14 + q() * 0.16, x, 0.05, z, { m: "stone", n: 9, s: [1.3, 0.8, 1] }); }
    g.add(b.done()); const w = new T.PlaneGeometry(80, 44, 90, 50); w.rotateX(-Math.PI / 2); w.translate(0, S, -20.4); const top = new T.Mesh(w, new T.MeshPhysicalMaterial({ color: "#2f8fc9", roughness: 0.12, clearcoat: 1, transparent: true, opacity: 0.88 })); g.add(top);
    const f = new T.PlaneGeometry(80, S, 90, 1); f.translate(0, S / 2, 1.6); const front = new T.Mesh(f, new T.MeshStandardMaterial({ color: "#1f86c4", roughness: 0.2, transparent: true, opacity: 0.38, depthWrite: false })); front.renderOrder = 3; g.add(front);
    const h = (x, z, t) => Math.sin(x * 1.1 + t * 1.3) * 0.055 + Math.sin(x * 0.45 - z * 0.8 + t * 0.9) * 0.06; g.userData.wave = h;
    return { sky: [[0, "#3a92da"], [0.4, "#9ad4f3"], [0.495, "#eaf7fb"], [0.5, "#4a9ecb"], [1, "#1c5f8c"]], water: S, tick: (t) => { const p = w.attributes.position; for (let i = 0; i < p.count; i++) p.setY(i, S + h(p.getX(i), p.getZ(i), t)); p.needsUpdate = true; w.computeVertexNormals(); const r = f.attributes.position; for (let i = 0; i < 91; i++) r.setY(i, S + h(r.getX(i), 1.6, t)); r.needsUpdate = true; } };
  },
  map(g) {
    const b = new Builder(); b.box("#7a4d2a", 13.6, 0.24, 8.8, 0, -0.16, 0, { m: "wood", b: 0.06 }); g.add(b.done());
    const t = picture("seamap", 1024, 660, (c, w, h) => { c.fillStyle = "#8cc4d6"; c.fillRect(0, 0, w, h); const q = rnd(3); for (let i = 0; i < 700; i++) { c.fillStyle = `rgba(255,255,255,${q() * 0.05})`; c.beginPath(); c.arc(q() * w, q() * h, q() * 40, 0, 7); c.fill(); } c.strokeStyle = "rgba(20,70,95,.28)"; c.lineWidth = 2; for (let i = 1; i < 10; i++) { c.beginPath(); c.moveTo((i * w) / 10, 0); c.lineTo((i * w) / 10, h); c.stroke(); } for (let i = 1; i < 6; i++) { c.beginPath(); c.moveTo(0, (i * h) / 6); c.lineTo(w, (i * h) / 6); c.stroke(); } c.strokeStyle = "#e9d9ae"; c.lineWidth = 26; c.strokeRect(6, 6, w - 12, h - 12); c.strokeStyle = "#7a5a2a"; c.lineWidth = 3; c.strokeRect(24, 24, w - 48, h - 48); c.save(); c.translate(w - 84, h - 84); c.strokeStyle = c.fillStyle = "#4a3a1c"; for (let i = 0; i < 8; i++) { c.rotate(Math.PI / 4); c.beginPath(); c.moveTo(0, -(i % 2 ? 24 : 42)); c.lineTo(6, 0); c.lineTo(-6, 0); c.fill(); } c.restore(); }, false);
    const m = new T.Mesh(new T.PlaneGeometry(13, 8.3), new T.MeshStandardMaterial({ map: t, roughness: 0.8 })); m.rotation.x = -Math.PI / 2; m.position.y = -0.03; m.receiveShadow = true; g.add(m); return { sky: [[0, "#143f49"], [1, "#0a2a32"]], above: 1 };
  },
  sky(g) { const tick = clouds(g, [[-6, -0.6, -5, 2.6], [-1, -1.4, -4, 3], [5, -0.8, -5, 2.8], [9, 0.4, -8, 3], [-10, 1, -9, 3], [2, 5.4, -11, 1.8], [-5, 6, -12, 1.5]]); return { sky: [[0, "#2f86d6"], [0.45, "#8fd0f5"], [0.62, "#f2fbff"], [1, "#ffffff"]], free: 1, tick }; },
  space(g) {
    const q = rnd(12), n = 900, p = new Float32Array(n * 3), c = new Float32Array(n * 3); for (let i = 0; i < n; i++) { const a = q() * 6.28, u = q() * 2 - 1, r = Math.sqrt(1 - u * u) * 55; p.set([Math.cos(a) * r, u * 55, Math.sin(a) * r], i * 3); const k = 0.35 + q() * 0.65; c.set([k, k * (0.85 + q() * 0.15), k], i * 3); }
    const s = new T.BufferGeometry(); s.setAttribute("position", new T.BufferAttribute(p, 3)); s.setAttribute("color", new T.BufferAttribute(c, 3)); g.add(new T.Points(s, new T.PointsMaterial({ size: 0.42, map: glowTex(), vertexColors: true, transparent: true, depthWrite: false, fog: false, blending: T.AdditiveBlending })));
    for (const [x, y, z, r, k, o] of [[-16, 8, -44, 34, "#5a3bb0", 0.5], [18, -6, -46, 38, "#14607a", 0.55], [2, 14, -48, 26, "#a03a6a", 0.35]]) { const h = new T.Sprite(new T.SpriteMaterial({ map: glowTex(), color: k, opacity: o, transparent: true, depthWrite: false, fog: false, blending: T.AdditiveBlending })); h.scale.setScalar(r); h.position.set(x, y, z); g.add(h); }
    return { sky: [[0, "#050817"], [0.5, "#0a1030"], [1, "#04060f"]], free: 1, dark: 1 };
  },
  inside(g, o, C = ["#3b2a78", "#1b5a78", "#24104a"], blobs = ["#8f6df2", "#3d9df2", "#14b8a2"]) {
    const q = rnd(4), all = []; for (let i = 0; i < 16; i++) { const h = new T.Sprite(new T.SpriteMaterial({ map: glowTex(), color: col(blobs[i % 3]), opacity: 0.1 + q() * 0.14, transparent: true, depthWrite: false, fog: false, blending: T.AdditiveBlending })); h.scale.setScalar(2 + q() * 6); h.position.set(-12 + q() * 24, -2 + q() * 9, -14 + q() * 6); g.add(h); all.push([h, h.position.clone(), q() * 6]); }
    const b = new Builder(); for (let i = 0; i < 9; i++) b.sph(blobs[i % 3], 0.5 + q() * 0.9, (i % 2 ? 1 : -1) * (6 + q() * 5), -1 + q() * 7, -6 - q() * 4, { m: "jelly", n: 18 }); g.add(b.done());
    return { sky: [[0, C[0]], [0.5, C[1]], [1, C[2]]], free: 1, dark: 0.6, tick: (t) => all.forEach(([h, p, s]) => h.position.set(p.x + Math.sin(t * 0.2 + s) * 0.8, p.y + Math.cos(t * 0.16 + s) * 0.6, p.z)) };
  },
  body(g) { const r = PLACE.inside(g, {}, ["#7a1f33", "#b23a4c", "#5a1428"], ["#ff7a88", "#ffb09a", "#e8455c"]), q = rnd(9), b = new Builder(); for (let i = 0; i < 14; i++) b.lat("#d92f42", [[0, 0.07], [0.14, 0.09], [0.27, 0.13], [0.33, 0], [0.27, -0.13], [0.14, -0.09], [0, -0.07]], -11 + q() * 22, -0.6 + q() * 7, -5 - q() * 5, { r: [q() * 180, 0, q() * 180], m: "gloss", n: 18 }); g.add(b.done()); return r; },
  plain(g) {
    const w = 60, P = []; for (let i = 0; i <= 26; i++) { const u = i / 26; P.push(u < 0.4 ? [16 - (u / 0.4) * 16.5, 0] : u < 0.7 ? [-0.5 - 3.5 * Math.sin(((u - 0.4) / 0.3) * 1.5708), 3.5 - 3.5 * Math.cos(((u - 0.4) / 0.3) * 1.5708)] : [-4, 3.5 + ((u - 0.7) / 0.3) * 12]); }
    const v = [], n = P.length, ix = []; P.forEach(([z, y]) => { for (const x of [-w / 2, w / 2]) v.push(x, y, z); }); for (let i = 0; i < n - 1; i++) ix.push(i * 2, i * 2 + 1, i * 2 + 2, i * 2 + 1, i * 2 + 3, i * 2 + 2); const s = new T.BufferGeometry(); s.setAttribute("position", new T.Float32BufferAttribute(v, 3)); s.setIndex(ix); s.computeVertexNormals(); const m = new T.Mesh(s, new T.MeshStandardMaterial({ color: "#1c6670", roughness: 0.85, side: T.DoubleSide })); m.receiveShadow = true; g.add(m); return { sky: [[0, "#0f4450"], [1, "#0a323c"]], studio: 1 };
  },
};
export const PLACES = Object.keys(PLACE), FREE = new Set(["sky", "space", "inside", "body"]);
/** The set itself, with everything the light needs to know. */
export function place(name, o = {}) {
  const g = new T.Group(), p = PLACE[name] || PLACE.plain, r = p(g, o), dome = sky(r.sky); g.add(dome);
  g.traverse((m) => { if (m.isMesh && m !== dome && m.material.userData.fin) m.castShadow = m.castShadow && !["street", "field"].includes(name) || m.castShadow; });
  const fog = r.room || r.studio || r.free || r.above ? null : new T.Fog(col(r.sky[2]?.[1] || "#cfe7ee"), 24, 62);
  return { ...r, obj: g, name, fog, env: r.dark ? 0.42 : r.studio ? 0.42 : r.room ? 0.5 : 0.6, sun: r.dark ? 1.9 : r.studio ? 2.5 : r.room ? 2.0 : 3, tint: r.warm ? "#ffe3b3" : r.dark ? "#eaf0ff" : "#fff4e2", fill: r.dark ? "#8f9dff" : "#bfe3f5" };
}
