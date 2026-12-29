// The board on which shapes explain themselves: thick coloured pieces that slide, turn, fold and fit into each other.
import { Moves, RAD, T, V, clamp, col, shape, smooth } from "./kit.js";
import { place as setUp } from "./places.js";
import * as fx from "./fx.js";

export const C = { ink: "#0f4c55", red: "#f0476c", yellow: "#ffb31a", blue: "#2c8fe6", green: "#1fb57b", violet: "#8b5cf0", grey: "#93a7ab", teal: "#17a398", white: "#fffdf7", orange: "#ff8130", board: "#fdf7e6" };
export const dir = (a, r = 1) => [Math.cos(a * RAD) * r, Math.sin(a * RAD) * r];
export const num = (x) => { const v = Math.round(x * 100) / 100; return String(Object.is(v, -0) ? 0 : v).replace("-", "−"); };
const paints = (c, o = {}) => new T.MeshPhysicalMaterial({ color: col(C[c] || c), roughness: 0.38, clearcoat: 0.5, clearcoatRoughness: 0.35, emissive: col(C[c] || c), emissiveIntensity: 0, transparent: !!o.op, opacity: o.op || 1, depthWrite: !o.op || o.op > 0.7, side: o.two ? T.DoubleSide : T.FrontSide });
const slab = (s, d, b = 0.018) => { const g = new T.ExtrudeGeometry(s, { depth: Math.max(0.002, d - 2 * b), bevelEnabled: b > 0, bevelSize: b * 0.9, bevelOffset: -b * 0.9, bevelThickness: b, bevelSegments: 2, curveSegments: 40 }); g.translate(0, 0, b); return g; };
const sector = (sw, R) => { const s = new T.Shape(); s.moveTo(0, 0); const n = Math.max(3, Math.ceil(Math.abs(sw) / 5)); for (let i = 0; i <= n; i++) s.lineTo(...dir((sw * i) / n, R)); s.closePath(); return s; };

/** One piece. Its moves count from the beginning of the step in which they are given. */
export class Piece {
  constructor(fig, obj, now = {}) { this.fig = fig; this.node = new T.Group(); this.turn = new T.Group(); this.node.add(this.turn); this.turn.add(obj); this.obj = obj; this.mv = new Moves({ v: 0, gl: 0, orb: 0, sx: 1, sy: 1, sz: 1, ...now }); this.node.visible = false; this.tags = []; this.mats = []; obj.traverse((m) => m.isMesh && m.material && m.material.emissive && !m.material.userData.shared && !m.material.userData.fin && this.mats.push(m.material)); (now.on || fig.g).add(this.node); fig.items.push(this); }
  to(d, dur, ease, v) { this.mv.to(this.fig.T + d, dur, ease, v); this.fig.until(d + dur); return this; }
  pop(d = 0, dur = 0.45) { return this.to(d, dur, "b", { v: 1 }); }
  hide(d = 0, dur = 0.3) { for (const g of this.tags) g.t1 = Math.min(g.t1, this.fig.T + d + dur * 0.6); return this.to(d, dur, "i", { v: 0 }); }
  glow(d = 0, dur = 1.1) { this.mv.to(this.fig.T + d, 0.25, "o", { gl: 0.75 }).to(this.fig.T + d + 0.25, 0.3, "", { gl: 0.25 }).to(this.fig.T + d + dur * 0.6, 0.25, "o", { gl: 0.7 }).to(this.fig.T + d + dur * 0.6 + 0.25, 0.4, "", { gl: 0 }); this.fig.until(d + dur + 0.2); return this; }
  /** Lift, go there, and be put down again. */
  fly(d, dur, v, up = 0.55) { this.to(d, dur, "s", v); const z = this.mv.now.z; this.mv.to(this.fig.T + d, dur * 0.3, "o", { z: z + up }).to(this.fig.T + d + dur * 0.75, dur * 0.25, "i", { z: v.z ?? z }); return this; }
  /** Words that stay with it. at: [x, y] in its own measures */
  say(text, at = [0, 0], o = {}) { this.fig.word(text, at, { ...o, of: this }); return this; }
  update(t) {
    const m = this.mv, g = (p) => m.at(p, t), v = g("v"); this.node.visible = v > 0.005; if (!this.node.visible) return; const o = g("orb"), c = Math.cos(o), s = Math.sin(o), px = g("px"), py = g("py"), x = g("x") - px, y = g("y") - py;
    this.node.position.set(px + x * c - y * s, py + x * s + y * c, g("z")); this.node.scale.setScalar(v * g("s")); this.obj.scale.set(g("sx"), g("sy"), g("sz")); this.turn.rotation.set(g("rx"), g("ry"), g("rz") + o, "ZYX"); const e = g("gl"); for (const q of this.mats) q.emissiveIntensity = (q.userData.lit || 0) + e; this.shape?.(g, t);
  }
}

export class Fig {
  constructor(p, say = [], o = {}) {
    this.p = p; this.say = say; this.q = p.style === "en" ? "?" : "؟"; this.root = new T.Group(); this.g = new T.Group(); this.root.add(this.g); this.items = []; this.fxs = []; this.tags = []; this.steps = []; this.frames = []; this.lean = []; this.quake = []; this.fade = new Moves({ o: 0 }); this.T = 0; this.end = 0;
    this.set = setUp(o.place || "plain", o); this.root.add(this.set.obj); this.g.position.set(0, o.y ?? 2.35, 0); if (o.board !== false) this.board(o.w || 7, o.h || 4.45);
  }
  board(w, h) {
    const s = shape([[-w / 2, -h / 2], [w / 2, -h / 2], [w / 2, h / 2], [-w / 2, h / 2]]), r = 0.22, q = new T.Shape(); q.moveTo(-w / 2 + r, -h / 2).lineTo(w / 2 - r, -h / 2).quadraticCurveTo(w / 2, -h / 2, w / 2, -h / 2 + r).lineTo(w / 2, h / 2 - r).quadraticCurveTo(w / 2, h / 2, w / 2 - r, h / 2).lineTo(-w / 2 + r, h / 2).quadraticCurveTo(-w / 2, h / 2, -w / 2, h / 2 - r).lineTo(-w / 2, -h / 2 + r).quadraticCurveTo(-w / 2, -h / 2, -w / 2 + r, -h / 2); void s;
    const m = new T.Mesh(slab(q, 0.12, 0.03), new T.MeshStandardMaterial({ color: col(C.board), roughness: 0.85 })); m.position.z = -0.12; m.receiveShadow = m.castShadow = true; m.userData.own = true; const f = new T.Mesh(slab(q, 0.14, 0.05), new T.MeshStandardMaterial({ color: col("#c98b4e"), roughness: 0.55 })); f.scale.set(1.028, 1.044, 1); f.position.z = -0.2; f.castShadow = true; f.userData.own = true; this.g.add(m, f); this.bw = w; this.bh = h;
  }
  until(d) { this.end = Math.max(this.end, this.T + d); }
  /** The next sentence begins. view: what the camera looks at, [left, bottom, right, top] */
  step(view, o = {}) {
    if (this.steps.length) this.T = this.close(); this.steps.push(this.T); this.end = this.T + 0.4; if (view || !this.frames.length) this.look(view, 0, o); return this;
  }
  close() { const i = this.steps.length - 1; return Math.max(this.end + 0.5, this.steps[i] + 1 + String(this.say[i] || "").split(/\s+/).filter(Boolean).length * 0.36); }
  look(v, d = 0, o = {}) { v ||= [-(this.bw || 7) / 2, -(this.bh || 4.4) / 2, (this.bw || 7) / 2, (this.bh || 4.4) / 2]; const y = this.g.position.y; this.frames.push({ t: this.T + d, box: new T.Box3(V(v[0], v[1] + y, 0), V(v[2], v[3] + y, 0)), mode: "plain", flat: this.bw > 0, cut: !this.frames.length, pad: o.pad ?? 0.97, drift: o.drift ?? 3.2, el: o.el ?? 5, yaw: o.yaw ?? 0 }); return this; }
  finish() { this.total = this.close() + 0.3; for (const g of this.tags) if (g.t1 == null) g.t1 = 1e9; return this; }
  update(t) { this.set.tick?.(t); for (const p of this.items) p.update(t); for (const e of this.fxs) { const on = t >= e.t0 && t < e.t1; e.obj.visible = on; if (on) e.at(t, (t - e.t0) / (e.t1 - e.t0)); } }

  // ---------------------------------------------------------------- pieces
  mesh(geo, c, o = {}) { const m = new T.Mesh(geo, paints(c, o)); m.castShadow = !o.op; m.receiveShadow = true; m.userData.own = true; if (o.op) m.renderOrder = 2; return m; }
  piece(obj, now) { return new Piece(this, obj, now); }
  /** A flat thick shape; its own zero is `at` (the middle when left out). */
  poly(pts, c, o = {}) { const at = o.at || [pts.reduce((a, p) => a + p[0], 0) / pts.length, pts.reduce((a, p) => a + p[1], 0) / pts.length], p = this.piece(this.mesh(slab(shape(pts.map((q) => [q[0] - at[0], q[1] - at[1]])), o.d ?? 0.1, o.b), c, o), { x: at[0], y: at[1], z: o.z ?? 0.01, on: o.on }); p.pts = pts; return p; }
  /** A piece of an angle: corner, where it begins (degrees), how wide. */
  wedge(at, a0, sw, c, o = {}) {
    const R = o.R ?? 0.62, mesh = this.mesh(slab(sector(sw, R), o.d ?? 0.12), c, o), p = this.piece(mesh, { x: at[0], y: at[1], z: o.z ?? 0.06, rz: a0 * RAD, sw, on: o.on }); let was = sw;
    p.shape = (g) => { const w = Math.round(g("sw") * 2) / 2; if (w === was) return; was = w; mesh.geometry.dispose(); mesh.geometry = slab(sector(Math.max(0.5, w), R), o.d ?? 0.12); }; p.R = R; if (o.text) p.say(o.text, dir(sw / 2, sw < 38 ? (R > 1.2 ? R * 0.76 : R + 0.26) : R * 0.62), { cls: "ink", ...o.tag }); return p;
  }
  bar(a, b, c = "ink", o = {}) {
    const g = new T.Group(), r = o.r ?? 0.045, m = this.mesh(new T.CylinderGeometry(r, r, 1, 14).translate(0, 0.5, 0), c, o), e = this.mesh(new T.SphereGeometry(r, 14, 10), c, o), f = e.clone(); e.material = f.material = m.material; g.add(m, e, f); const p = this.piece(g, { x: a[0], y: a[1], z: o.z ?? 0.12, bx: b[0], by: b[1], v: 1, on: o.on, len: 0 }), d = V(), up = V(0, 1, 0);
    p.shape = (q) => { d.set(q("bx") - p.mv.at("x", p.now), q("by") - p.mv.at("y", p.now), 0); const L = Math.max(0.0001, d.length()), k = q("len"); g.visible = k > 0.002; g.quaternion.setFromUnitVectors(up, d.normalize()); m.scale.y = L * k; f.position.y = L * k; }; const up0 = p.update.bind(p); p.update = (t) => { p.now = t; up0(t); }; p.draw = (d = 0, dur = 0.7) => p.to(d, dur, "s", { len: 1 }); p.pop = p.draw; return p;
  }
  dot(at, c = "red", o = {}) { return this.piece(this.mesh(new T.SphereGeometry(o.r ?? 0.1, 20, 14), c, o), { x: at[0], y: at[1], z: o.z ?? 0.12, on: o.on }); }
  box(w, h, d, c, now = {}, o = {}) { const g = slab(shape([[-w / 2, -h / 2], [w / 2, -h / 2], [w / 2, h / 2], [-w / 2, h / 2]]), d, o.b ?? 0.02); return this.piece(this.mesh(g, c, o), { z: 0.01, ...now }); }
  disc(at, R, c, o = {}) { const s = new T.Shape(); s.absarc(0, 0, R, 0, 6.2832); return this.piece(this.mesh(slab(s, o.d ?? 0.08), c, o), { x: at[0], y: at[1], z: o.z ?? 0.01, on: o.on }); }
  ring(at, R, c = "ink", o = {}) { return this.piece(this.mesh(new T.TorusGeometry(R, o.r ?? 0.045, 12, 72, (o.arc ?? 360) * RAD), c, o), { x: at[0], y: at[1], z: o.z ?? 0.1, rz: (o.a0 || 0) * RAD, on: o.on }); }
  /** Little lines on a side: sides with the same number of them are equally long. */
  ticks(a, b, n, c = "red") { const m = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2], L = Math.hypot(b[0] - a[0], b[1] - a[1]), u = [(b[0] - a[0]) / L, (b[1] - a[1]) / L], out = []; for (let i = 0; i < n; i++) { const k = (i - (n - 1) / 2) * 0.12, x = m[0] + u[0] * k, y = m[1] + u[1] * k; out.push(this.bar([x - u[1] * 0.13, y + u[0] * 0.13], [x + u[1] * 0.13, y - u[0] * 0.13], c, { r: 0.028, z: 0.17 })); } return out; }
  square(at, a0, c = "ink", s = 0.24) { const u = dir(a0, s), v = dir(a0 + 90, s), p = [at[0] + u[0], at[1] + u[1]], q = [p[0] + v[0], p[1] + v[1]], r = [at[0] + v[0], at[1] + v[1]]; return [this.bar(p, q, c, { r: 0.022 }), this.bar(r, q, c, { r: 0.022 })]; }
  arrow(a, b, c = "red", o = {}) { const f = fx.arrow(C[c] || c, o.r ?? 0.05), p = this.piece(f.obj, { x: a[0], y: a[1], z: o.z ?? 0.2, bx: b[0], by: b[1], v: 1, len: 0, on: o.on }), O = V(), B = V(); p.shape = (q) => { B.set(q("bx") - q("x"), q("by") - q("y"), 0); f.put(O, B, q("len")); }; p.draw = p.pop = (d = 0, dur = 0.7) => p.to(d, dur, "s", { len: 1 }); return p; }
  spark(at, d, size = 0.5, c = "#ffd34d") { const e = fx.sparks(c, size, this.fxs.length + 1); e.obj.position.set(at[0], at[1], 0.3); e.t0 = this.T + d; e.t1 = e.t0 + e.len; this.g.add(e.obj); this.fxs.push(e); return e; }
  word(text, at, o = {}) {
    const g = { text: String(text), cls: o.cls ?? "ink", color: o.color ? C[o.color] || o.color : null, t0: this.T + (o.d ?? 0.3), t1: o.end != null ? this.T + o.end : null, fix: o.fix }, v = V(), of = o.of; g.p = () => (of ? of.turn.localToWorld(v.set(at[0], at[1], o.z ?? 0.15)) : this.g.localToWorld(v.set(at[0], at[1], o.z ?? 0.15))); if (of) { of.tags.push(g); g.a = { node: of.node }; } g.t1 ??= 1e9; this.tags.push(g); return g;
  }
  /** What has been found, in one line under the shape. */
  sum(text, d = 0, at) { if (this.last) this.last.t1 = Math.min(this.last.t1, this.T + d); (this.last = text ? this.word(text, at || [0, -(this.bh || 4.4) / 2 + 0.34], { d, cls: "big" }) : null); if (text) this.until(d + 0.7); return this.last; }
  drop(list, d = 0) { list.flat(3).forEach((p) => p?.hide?.(d)); }
}
export { RAD, clamp, smooth };
