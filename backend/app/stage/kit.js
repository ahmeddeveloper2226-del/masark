// What everything on the stage is made of: shapes with soft edges, materials that take the light, and time.
import * as T from "three";
import { mergeGeometries } from "./vendor/BufferGeometryUtils.js";

export { T };
export const PAL = {
  ink: "#eaf6f4", soft: "#8fa9ab", line: "#1d5560", panel: "#0a2f38", night: "#062a31", brand: "#14b8a2", mint: "#6fe9d6", sun: "#ffc23d", rose: "#f4576a", violet: "#8f6df2",
  sky: "#3d9df2", good: "#2fbf7f", bad: "#ff5a5f", white: "#ffffff", black: "#1b1f24", grey: "#8b949b", red: "#e23b3b", orange: "#f5892b", wood: "#a8703f", brown: "#7a4a2a", gold: "#f0b429",
  silver: "#c9d2d8", steel: "#8d99a3", leaf: "#4c9f3a", skin: "#d9a07a", sand: "#e0bd84", stone: "#9b9a94", brick: "#b4533c", paper: "#fbf6e9", navy: "#23395d", cream: "#f6ead2",
};
const cache = new Map();
export const col = (c) => { const k = PAL[c] || c; if (!cache.has(k)) cache.set(k, new T.Color(k)); return cache.get(k); };
export const lerp = (a, b, k) => a + (b - a) * k, clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), RAD = Math.PI / 180;
export const smooth = (x) => { x = clamp(x); return x * x * (3 - 2 * x); };
export const rnd = (seed) => { let s = seed * 9301 + 49297; return () => { s = (s * 16807 + 11) % 2147483647; return (s & 0xfffff) / 0x100000; }; };

// ---------------------------------------------------------------- pictures painted here, for wood, brick, grass...
const tex = new Map();
export function picture(name, w, h, paint, rep = true) {
  if (tex.has(name)) return tex.get(name);
  const c = document.createElement("canvas"); c.width = w; c.height = h;
  paint(c.getContext("2d"), w, h);
  const t = new T.CanvasTexture(c); t.colorSpace = T.SRGBColorSpace; t.anisotropy = 4;
  if (rep) t.wrapS = t.wrapT = T.RepeatWrapping;
  tex.set(name, t); return t;
}
const speck = (g, w, h, n, a, r = 1.4) => { const q = rnd(7); for (let i = 0; i < n; i++) { g.fillStyle = q() > 0.5 ? `rgba(255,255,255,${a * q()})` : `rgba(0,0,0,${a * q()})`; g.fillRect(q() * w, q() * h, 1 + q() * r, 1 + q() * r); } };
const GRAIN = {
  wood: [0.6, 0.62, (g, w, h) => { g.fillStyle = "#fff"; g.fillRect(0, 0, w, h); const q = rnd(3); for (let i = 0; i < 70; i++) { g.strokeStyle = `rgba(60,25,5,${0.05 + q() * 0.16})`; g.lineWidth = 0.6 + q() * 2.4; const y = q() * h; g.beginPath(); g.moveTo(0, y); for (let x = 0; x <= w; x += 16) g.lineTo(x, y + Math.sin(x / 40 + i) * 3); g.stroke(); } }],
  brick: [0.75, 0.9, (g, w, h) => { g.fillStyle = "#d8cfc4"; g.fillRect(0, 0, w, h); const q = rnd(5); for (let r = 0; r < 8; r++) for (let k = -1; k < 5; k++) { const v = 205 + q() * 50; g.fillStyle = `rgb(${v},${v - 8},${v - 12})`; g.fillRect(k * 64 + (r % 2) * 32 + 2, r * 32 + 2, 60, 28); } speck(g, w, h, 1600, 0.12); }],
  plaster: [0.3, 0.95, (g, w, h) => { g.fillStyle = "#fff"; g.fillRect(0, 0, w, h); speck(g, w, h, 5000, 0.07, 3); }],
  road: [0.5, 0.95, (g, w, h) => { g.fillStyle = "#e8e8e8"; g.fillRect(0, 0, w, h); speck(g, w, h, 9000, 0.3); }],
  grass: [0.35, 1, (g, w, h) => { g.fillStyle = "#e6e6e6"; g.fillRect(0, 0, w, h); const q = rnd(9); for (let i = 0; i < 5200; i++) { const v = 150 + q() * 105; g.strokeStyle = `rgba(${v},${v},${v * 0.8},.55)`; const x = q() * w, y = q() * h; g.beginPath(); g.moveTo(x, y); g.lineTo(x + q() * 4 - 2, y - 3 - q() * 6); g.stroke(); } }],
  sand: [0.25, 1, (g, w, h) => { g.fillStyle = "#f4f4f4"; g.fillRect(0, 0, w, h); const q = rnd(4); for (let i = 0; i < 26; i++) { g.strokeStyle = `rgba(90,60,20,${0.05 + q() * 0.05})`; g.lineWidth = 2; const y = (i / 26) * h; g.beginPath(); for (let x = 0; x <= w; x += 8) g.lineTo(x, y + Math.sin((x / w) * 6.283 * 2 + i) * 4); g.stroke(); } speck(g, w, h, 6000, 0.12); }],
  stone: [0.45, 0.95, (g, w, h) => { g.fillStyle = "#e9e9e9"; g.fillRect(0, 0, w, h); const q = rnd(8); for (let i = 0; i < 90; i++) { const v = q() > 0.5 ? 255 : 50; g.fillStyle = `rgba(${v},${v},${v},${q() * 0.09})`; g.beginPath(); g.arc(q() * w, q() * h, 6 + q() * 32, 0, 7); g.fill(); } speck(g, w, h, 7000, 0.18, 2); }],
  cloth: [2.2, 0.92, (g, w, h) => { g.fillStyle = "#fff"; g.fillRect(0, 0, w, h); for (let i = 0; i < w; i += 4) { g.fillStyle = "rgba(0,0,0,.05)"; g.fillRect(i, 0, 2, h); g.fillRect(0, i, w, 2); } }],
  wool: [1.2, 1, (g, w, h) => { g.fillStyle = "#fff"; g.fillRect(0, 0, w, h); const q = rnd(6); for (let i = 0; i < 500; i++) { g.strokeStyle = `rgba(60,50,40,${q() * 0.2})`; g.beginPath(); g.arc(q() * w, q() * h, 3 + q() * 7, 0, 5); g.stroke(); } }],
};

// ---------------------------------------------------------------- materials: colour stands on the shape, so a thing needs only a few of them
const FIN = {
  satin: { roughness: 0.5 }, matte: { roughness: 0.92 }, gloss: { roughness: 0.16, clearcoat: 1, clearcoatRoughness: 0.12 }, skin: { roughness: 0.62, sheen: 0.4, sheenRoughness: 0.5, sheenColor: new T.Color("#ff9d7a") },
  metal: { roughness: 0.26, metalness: 1 }, dull: { roughness: 0.55, metalness: 0.7 }, chrome: { roughness: 0.06, metalness: 1 }, jelly: { roughness: 0.18, transparent: true, opacity: 0.62, clearcoat: 1, depthWrite: false },
  glass: { roughness: 0.04, metalness: 0, transparent: true, opacity: 0.26, clearcoat: 1, depthWrite: false, side: T.DoubleSide }, glow: { roughness: 0.4, emissiveIntensity: 1 }, ghost: { roughness: 0.9, transparent: true, opacity: 0.16, depthWrite: false, side: T.DoubleSide },
};
const mats = new Map();
export function mat(fin) {
  if (mats.has(fin)) return mats.get(fin);
  const f = FIN[fin], g = GRAIN[fin], phys = f && (f.clearcoat || f.sheen);
  const m = g ? new T.MeshStandardMaterial({ vertexColors: true, roughness: g[1], map: picture("g_" + fin, 256, 256, g[2]) }) : new (phys ? T.MeshPhysicalMaterial : T.MeshStandardMaterial)({ vertexColors: true, ...f });
  if (fin === "glow") { m.onBeforeCompile = (s) => { s.fragmentShader = s.fragmentShader.replace("#include <emissivemap_fragment>", "totalEmissiveRadiance += diffuseColor.rgb * .6;"); }; m.customProgramCacheKey = () => "glow"; }
  m.userData.fin = fin; mats.set(fin, m); return m;
}

// ---------------------------------------------------------------- shapes
function rounded(w, h, d, r, n) {
  if (r < 0.012) return new T.BoxGeometry(w, h, d);
  n ??= Math.min(w, h, d) < 0.2 ? 1 : 2;
  r = Math.min(r, w / 2, h / 2, d / 2) * 0.999;
  const s = n * 2 + 1, g = new T.BoxGeometry(1, 1, 1, s, s, s).toNonIndexed(), p = g.attributes.position, q = g.attributes.normal, v = new T.Vector3(), m = new T.Vector3(), half = 0.5 / s;
  for (let i = 0; i < p.count; i++) {
    v.fromBufferAttribute(p, i); m.copy(v);
    m.x -= Math.sign(m.x) * half; m.y -= Math.sign(m.y) * half; m.z -= Math.sign(m.z) * half; m.normalize();
    p.setXYZ(i, (w / 2 - r) * Math.sign(v.x) + m.x * r, (h / 2 - r) * Math.sign(v.y) + m.y * r, (d / 2 - r) * Math.sign(v.z) + m.z * r); q.setXYZ(i, m.x, m.y, m.z);
  }
  return g;
}
export const V = (x = 0, y = 0, z = 0) => new T.Vector3(x, y, z);
export const curve = (pts, closed = false) => new T.CatmullRomCurve3(pts.map((p) => V(...p)), closed, "catmullrom", 0.5);
export function shape(pts, soft) {
  const s = new T.Shape();
  if (soft) { const c = new T.SplineCurve([...pts, pts[0]].map((p) => new T.Vector2(...p))); c.getPoints(pts.length * 6).forEach((p, i) => (i ? s.lineTo(p.x, p.y) : s.moveTo(p.x, p.y))); } else pts.forEach((p, i) => (i ? s.lineTo(...p) : s.moveTo(...p)));
  return s;
}

/** Builds a thing: every shape goes into a bucket of its material, and what moves by itself is a part. */
export class Builder {
  constructor() { this.root = new T.Group(); this.b = new Map(); this.parts = {}; this.kids = []; }
  /** c colour, g geometry; o: m material, r [x,y,z] degrees, s scale, k darker at its foot */
  put(c, g, x, y, z, o = {}) {
    if (g.index) g = g.toNonIndexed();
    if (o.s) { const s = Array.isArray(o.s) ? o.s : [o.s, o.s, o.s]; g.scale(...s); }
    if (o.r) g.applyMatrix4(new T.Matrix4().makeRotationFromEuler(new T.Euler(...o.r.map((a) => a * RAD))));
    g.translate(x, y, z);
    const fin = o.m || "satin", n = g.attributes.position.count, rgb = col(c), a = new Float32Array(n * 3), p = g.attributes.position;
    g.computeBoundingBox(); const lo = g.boundingBox.min.y, hh = Math.max(0.001, g.boundingBox.max.y - lo), dark = o.k ?? 0.14;
    for (let i = 0; i < n; i++) { const k = 1 - dark * (1 - (p.getY(i) - lo) / hh); a[i * 3] = rgb.r * k; a[i * 3 + 1] = rgb.g * k; a[i * 3 + 2] = rgb.b * k; }
    g.setAttribute("color", new T.BufferAttribute(a, 3));
    if (GRAIN[fin]) { const q = g.attributes.normal, u = g.attributes.uv, k = (o.u || 1) * GRAIN[fin][0]; for (let i = 0; i < n; i++) { const ax = Math.abs(q.getX(i)), ay = Math.abs(q.getY(i)), az = Math.abs(q.getZ(i)); u.setXY(i, (ax > ay && ax > az ? p.getZ(i) : p.getX(i)) * k, (ay > ax && ay > az ? p.getZ(i) : p.getY(i)) * k); } }
    for (const name of Object.keys(g.attributes)) if (!["position", "normal", "uv", "color"].includes(name)) g.deleteAttribute(name);
    if (!this.b.has(fin)) this.b.set(fin, []);
    this.b.get(fin).push(g); return this;
  }
  box(c, w, h, d, x = 0, y = 0, z = 0, o = {}) { return this.put(c, rounded(w, h, d, o.b ?? Math.min(w, h, d) * 0.12, o.n), x, y, z, o); }
  sph(c, r, x = 0, y = 0, z = 0, o = {}) { return this.put(c, new T.SphereGeometry(r, o.n || 22, (o.n || 22) * 0.7 | 0, 0, 6.2832, 0, (o.cut ?? 1) * Math.PI), x, y, z, o); }
  cyl(c, a, b, h, x = 0, y = 0, z = 0, o = {}) { return this.put(c, new T.CylinderGeometry(a, b, h, o.n || 24, 1, !!o.open), x, y, z, o); }
  cap(c, r, l, x = 0, y = 0, z = 0, o = {}) { return this.put(c, new T.CapsuleGeometry(r, l, o.n ? 3 : 4, o.n || 12), x, y, z, o); }
  lat(c, pts, x = 0, y = 0, z = 0, o = {}) { const q = o.hard ? pts.map((p) => new T.Vector2(...p)) : new T.SplineCurve(pts.map((p) => new T.Vector2(...p))).getPoints(pts.length * 3).map((p) => new T.Vector2(Math.max(0, p.x), p.y)); const g = new T.LatheGeometry(q, o.n || 26), P = g.attributes.position, N = g.attributes.normal; let out = 0; for (let i = 0; i < P.count; i++) out += P.getX(i) * N.getX(i) + P.getZ(i) * N.getZ(i);
    if (out < 0) { const I = g.index; for (let i = 0; i < I.count; i += 3) { const a = I.getX(i); I.setX(i, I.getX(i + 1)); I.setX(i + 1, a); } for (let i = 0; i < N.count; i++) N.setXYZ(i, -N.getX(i), -N.getY(i), -N.getZ(i)); } return this.put(c, g, x, y, z, o); }
  tor(c, R, r, x = 0, y = 0, z = 0, o = {}) { return this.put(c, new T.TorusGeometry(R, r, 10, o.n || 30, (o.arc ?? 360) * RAD), x, y, z, o); }
  tube(c, pts, r, o = {}) { return this.put(c, new T.TubeGeometry(o.hard ? path(pts) : curve(pts, o.close), o.n || pts.length * 8, r, o.q || 9, !!o.close), o.x || 0, o.y || 0, o.z || 0, o); }
  ext(c, pts, d, x = 0, y = 0, z = 0, o = {}) { const b = o.b ?? 0.02; const g = new T.ExtrudeGeometry(pts instanceof T.Shape ? pts : shape(pts, o.soft), { depth: Math.max(0.001, d - 2 * b), bevelEnabled: b > 0, bevelSize: b, bevelThickness: b, bevelSegments: 2, curveSegments: 14 }); g.translate(0, 0, -(d - 2 * b) / 2); return this.put(c, g, x, y, z, o); }
  /** Words or a picture on a flat piece. */
  sign(paint, w, h, x = 0, y = 0, z = 0, o = {}) {
    const c = document.createElement("canvas"); c.width = Math.round(256 * Math.max(1, w / h)); c.height = Math.round(c.width * h / w);
    paint(c.getContext("2d"), c.width, c.height);
    const t = new T.CanvasTexture(c); t.colorSpace = T.SRGBColorSpace; t.anisotropy = 4;
    const m = new T.Mesh(new T.PlaneGeometry(w, h), new T.MeshStandardMaterial({ map: t, transparent: !!o.clear, roughness: 0.6, side: o.both ? T.DoubleSide : T.FrontSide, emissive: o.lit ? "#ffffff" : "#000000", emissiveMap: o.lit ? t : null, emissiveIntensity: o.lit || 0 }));
    m.position.set(x, y, z); if (o.r) m.rotation.set(...o.r.map((a) => a * RAD)); m.userData.own = true; this.root.add(m); return this;
  }
  part(name, x, y, z, make) { const b = new Builder(); make(b); const g = b.done(); g.position.set(x, y, z); g.name = name; this.root.add(g); this.parts[name] = g; Object.assign(this.parts, b.parts, { [name]: g }); return this; }
  done() {
    for (const [fin, list] of this.b) { const m = new T.Mesh(mergeGeometries(list), mat(fin)); m.castShadow = !["glass", "ghost", "glow", "jelly"].includes(fin); m.receiveShadow = fin !== "glow"; if (fin === "glass" || fin === "jelly") m.renderOrder = 2; this.root.add(m); list.forEach((g) => g.dispose()); }
    this.b.clear(); return this.root;
  }
}
function path(pts) { const p = new T.CurvePath(); for (let i = 1; i < pts.length; i++) p.add(new T.LineCurve3(V(...pts[i - 1]), V(...pts[i]))); return p; }

// ---------------------------------------------------------------- time: everything that changes is written down once, so any moment can be looked at
const EASE = { l: (x) => x, o: (x) => 1 - (1 - x) ** 3, i: (x) => x * x, p: (x) => x, b: (x) => 1 + 2.2 * (x - 1) ** 3 + 1.2 * (x - 1) ** 2, "": (x) => (x < 0.5 ? 4 * x * x * x : 1 - (-2 * x + 2) ** 3 / 2), s: (x) => x * x * (3 - 2 * x), g: (x) => (x < 0.72 ? (x / 0.72) ** 2 : 1 - 0.14 * Math.sin(((x - 0.72) / 0.28) * Math.PI)) };
export class Moves {
  constructor(now = {}) { this.now = { x: 0, y: 0, z: 0, rx: 0, ry: 0, rz: 0, s: 1, k: 1, ...now }; this.a = {}; }
  to(at, dur, ease, vals) {
    for (const p in vals) { const keys = (this.a[p] ||= []); if (!keys.length || keys[keys.length - 1][0] < at) keys.push([at, this.now[p] ?? 0]); keys.push([at + Math.max(dur, 0.0001), vals[p], ease || ""]); this.now[p] = vals[p]; }
    return this;
  }
  set(at, vals) { return this.to(at, 0, "l", vals); }
  at(p, t) {
    const k = this.a[p]; if (!k) return this.now[p] ?? 0;
    if (t < k[0][0]) return k[0][1];
    let i = k.length - 1; while (i > 0 && t < k[i][0]) i--;
    if (i === k.length - 1) return k[i][1];
    const n = k[i + 1]; return k[i][1] + (n[1] - k[i][1]) * (EASE[n[2]] || EASE[""])((t - k[i][0]) / (n[0] - k[i][0]));
  }
}
export const glowTex = () => picture("halo", 128, 128, (g) => { const a = g.createRadialGradient(64, 64, 0, 64, 64, 64); a.addColorStop(0, "rgba(255,255,255,1)"); a.addColorStop(0.3, "rgba(255,255,255,.45)"); a.addColorStop(1, "rgba(255,255,255,0)"); g.fillStyle = a; g.fillRect(0, 0, 128, 128); }, false);
export function halo(c, size) { const m = new T.Sprite(new T.SpriteMaterial({ map: glowTex(), color: col(c), transparent: true, blending: T.AdditiveBlending, depthWrite: false })); m.scale.setScalar(size); m.renderOrder = 4; return m; }
