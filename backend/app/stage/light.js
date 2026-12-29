// A ray of light on a mirror and on water, and the Earth cut open.
import { C, Fig, RAD, clamp, dir } from "./board.js";
import { T, V, smooth } from "./kit.js";
import { add, deg, n0 } from "./shapes.js";
import { EARTH } from "./things.js";

const back = (w) => (w + 180) % 360;
/** Little flashes that run along a path of points, again and again; `v`: how fast on every piece. */
const flashes = (f, path, v, c, from = 0) => { const L = path.slice(1).map((q, i) => Math.hypot(q[0] - path[i][0], q[1] - path[i][1])), D = L.map((l, i) => l / v[i]), all = D.reduce((a, b) => a + b, 0), n = Math.max(2, Math.round(all / 0.55)); for (let k = 0; k < n; k++) { const p = f.dot(path[0], c, { r: 0.075, z: 0.17 }).pop(from, 0.2); p.shape = (_, t) => { let s = (((t - f.t0 - from) * 1 + (k * all) / n) % all + all) % all, i = 0; while (i < D.length - 1 && s > D[i]) s -= D[i++]; const u = Math.min(1, s / D[i]); p.node.position.set(path[i][0] + (path[i + 1][0] - path[i][0]) * u, path[i][1] + (path[i + 1][1] - path[i][1]) * u, 0.17); }; } };

export function ray(p, say) {
  const f = new Fig(p, say), show = p.show || "reflect", R = 2.35; f.t0 = 0;
  if (show === "critical") {
    const n = 1.33, O = [0, 0.35], lim = Math.asin(1 / n) / RAD; f.step(); f.poly([[-3.35, -2.05], [3.35, -2.05], [3.35, O[1]], [-3.35, O[1]]], "#5bb4f0", { op: 0.5, d: 0.05, z: 0.005 }).pop(0); f.bar([-3.35, O[1]], [3.35, O[1]], "blue", { r: 0.03 }).draw(0.2, 0.6); for (let y = -1.9; y < 2; y += 0.3) f.bar([0, y], [0, y + 0.15], "ink", { r: 0.012, z: 0.06 }).draw(0.5, 0.2);
    let old = []; const go = (i, c) => { const a = add(O, dir(back(90 - i), 2.6)), s = n * Math.sin(i * RAD), out = s < 0.999 ? dir(90 - Math.asin(s) / RAD, R * 0.75) : i < lim + 1 ? [3.1, 0.04] : dir(-(90 - i), 2.6); f.drop(old); old = [f.bar(a, O, c).draw(0.2, 0.7), f.bar(O, add(O, out), c).draw(0.9, 0.7), f.wedge(O, 270 - i, i, "yellow", { R: 0.8, text: deg(Math.round(i)) }).pop(1.6)]; if (s > 1.02) old.push(f.wedge(O, 270, i, "yellow", { R: 0.8, text: deg(Math.round(i)) }).pop(2)); old[1].glow(1.8); };
    go(25, "red"); f.step(); go(lim, "orange"); f.step(); go(65, "red"); return f.finish();
  }
  const i = clamp(n0(p.angle, 45), 20, 70), mirror = show === "reflect", O = mirror ? [0, -1.35] : [0, 0.1], a = add(O, dir(90 + i, mirror ? 3 : 2.5)); f.step(); const n = n0(p.n, 1.5), r = Math.asin(Math.sin(i * RAD) / n) / RAD, b = mirror ? add(O, dir(90 - i, 3)) : add(O, dir(270 + r, 2.35));
  if (mirror) { f.box(5.6, 0.16, 0.3, "#b9d3dc", { x: 0, y: O[1] - 0.1 }).pop(0); for (let x = -2.6; x < 2.7; x += 0.35) f.bar([x, O[1] - 0.18], [x - 0.16, O[1] - 0.36], "ink", { r: 0.014, z: 0.06 }).draw(0.3, 0.2); }
  else { f.poly([[-3.35, -2.05], [3.35, -2.05], [3.35, O[1]], [-3.35, O[1]]], "#5bb4f0", { op: 0.45, d: 0.05, z: 0.005 }).pop(0); f.bar([-3.35, O[1]], [3.35, O[1]], "blue", { r: 0.03 }).draw(0.2, 0.6); }
  f.bar(a, O, "red", { r: 0.05 }).draw(0.7, 0.9); const go = f.bar(O, b, "red", { r: 0.05 }).draw(1.6, 0.9); if (!mirror) { const e = dir(270 + i, 2.35); for (let k = 0; k < 7; k++) f.bar(add(O, [(e[0] * k) / 7, (e[1] * k) / 7]), add(O, [(e[0] * (k + 0.5)) / 7, (e[1] * (k + 0.5)) / 7]), "#7d9aa0", { r: 0.014, z: 0.06 }).draw(2.6 + k * 0.05, 0.1); } go.glow(2.5); flashes(f, [a, O, b], mirror ? [1.6, 1.6] : [1.7, 1.7 / n], "#fff3b0", 2.6);
  f.step(); const lo = mirror ? O[1] : -2, hi = 1.95; for (let y = lo; y < hi; y += 0.26) f.bar([0, y], [0, Math.min(hi, y + 0.13)], "ink", { r: 0.012, z: 0.06 }).draw(0.1, 0.2); const w = f.wedge(O, 90, i, "yellow", { R: 0.95, text: deg(i) }).pop(0.4); void w;
  if (mirror) { const q = f.wedge(O, 90, i, "blue", { R: 0.95, z: 0.1 }).pop(1.2); q.to(1.6, 1.3, "s", { rz: (90 - i) * RAD }); f.spark(O, 2.9, 0.6); q.glow(2.9).say(deg(i), dir(i / 2, 0.6), { d: 2.9, cls: "ink" }); f.sum(`${deg(i)} = ${deg(i)}`, 3.4, [0, 1.75]); return f.finish(); }
  f.wedge(O, 270, r, "blue", { R: 0.95, text: deg(Math.round(r)) }).pop(1.2).glow(1.8); f.step(); f.sum(`sin ${deg(i)} ÷ sin ${deg(Math.round(r))} = ${n}`, 0.3, [1.2, 1.7]); return f.finish();
}

const LAYERS = [["القشرة", "crust"], ["الوشاح", "mantle"], ["اللب الخارجي", "outer core"], ["اللب الداخلي", "inner core"]];
/** The Earth with a quarter taken out. */
export function layers(p, say) {
  const f = new Fig(p, say, { board: false, y: 0 }), R = 1.55, cy = 1.75, r = [R, 1.47, 0.82, 0.42], c = ["#8a6a4a", "#e8662c", "#f6a821", "#fff0a0"], hid = 135 * RAD, see = [-2.7, 0, 3.3, 3.5], o = { pad: 1.05, el: 14, yaw: 0, drift: 7 }; f.step(see, o);
  const skin = (from, much) => { const cv = document.createElement("canvas"); cv.width = 1024; cv.height = 512; EARTH(cv.getContext("2d"), 1024, 512); const t = new T.CanvasTexture(cv); t.colorSpace = T.SRGBColorSpace; t.wrapS = T.RepeatWrapping; t.repeat.x = much / (2 * Math.PI); t.offset.x = from / (2 * Math.PI); const m = new T.Mesh(new T.SphereGeometry(R, 48, 32, from, much), new T.MeshStandardMaterial({ map: t, roughness: 0.6, side: T.DoubleSide })); m.castShadow = true; m.userData.own = true; return m; }, face = (i, a) => { const m = new T.Mesh(new T.RingGeometry(r[i + 1] || 0, r[i], 48, 1, -Math.PI / 2, Math.PI), new T.MeshStandardMaterial({ color: c[i], roughness: 0.7, side: T.DoubleSide, emissive: new T.Color(c[i]), emissiveIntensity: 0.12 + i * 0.13 })); m.rotation.y = a; m.userData.own = true; return m; };
  const g = new T.Group(); g.add(skin(hid, Math.PI * 1.5)); for (const a of [-45 * RAD, -135 * RAD]) for (let i = 0; i < 4; i++) g.add(face(i, a)); const core = new T.Mesh(new T.SphereGeometry(r[3], 32, 24), new T.MeshStandardMaterial({ color: c[3], emissive: new T.Color("#ffcf4a"), emissiveIntensity: 0.55 })), outer = new T.Mesh(new T.SphereGeometry(r[2], 40, 28, hid, Math.PI * 1.5), new T.MeshStandardMaterial({ color: c[2], side: T.DoubleSide })); core.userData.own = outer.userData.own = true; g.add(core, outer);
  f.piece(g, { y: cy }).pop(0, 0.6); const lid = f.piece(skin(45 * RAD, Math.PI / 2), { y: cy }).pop(0, 0.6); lid.to(1.8, 1.4, "s", { z: 1.5, y: cy + 0.4 }).hide(3, 0.5);
  const name = (i, y, d) => { const q = LAYERS[i][p.style === "ar_pure" ? 0 : 1], m = (r[i] + (r[i + 1] || 0)) / 2, k = Math.SQRT1_2, dy = Math.sqrt(Math.max(0, m * m - 0.2 * 0.2)); void dy; const from = [m * k * (0.84 + 0.12 * m), cy + (y - cy) * 0.22]; f.dot(from, "white", { r: 0.045, z: R + 0.05 }).pop(d, 0.2); f.bar(from, [1.75, y], "white", { r: 0.016, z: R + 0.05 }).draw(d + 0.1, 0.4); f.word(q, [2.3, y], { d: d + 0.4, cls: "chip", color: ["#c8a27c", "#ff9a6a", "#ffc257", "#fff0a0"][i], z: R }); };
  f.step(see, o); name(0, 3.0, 0.2); name(1, 2.35, 1.4); f.step(see, o); name(2, 1.5, 0.2); name(3, 0.8, 1.4); f.spark([0, cy], 1.4, 0.8); return f.finish();
}
void V; void smooth; void C;

/** The lock and the key: what fits is cut in two, another shape finds no place, and heat spoils the lock. */
export function enzyme(p, say) {
  const f = new Fig(p, say), Y = -1.35, notch = 0.62, body = (n, q) => [[-1.5, Y], [1.5, Y], [1.5, Y + 0.95 + q], [1.1, Y + 1.25], [n, Y + 1.25], [0, Y + 1.25 - n * 1.15], [-n, Y + 1.25], [-1.1, Y + 1.25], [-1.5, Y + 0.95 + q]], left = [[-notch, 0], [0, -notch * 1.15], [0, 0.62], [-notch, 0.62]], right = [[notch, 0], [notch, 0.62], [0, 0.62], [0, -notch * 1.15]], top = Y + 1.27;
  const E = f.poly(body(notch, 0), "violet", { at: [0, Y], d: 0.34 }), l = f.poly(left, "yellow", { at: [0, 0], d: 0.3 }), r = f.poly(right, "orange", { at: [0, 0], d: 0.3 }), o = f.disc([2.45, 1.1], 0.52, "blue", { d: 0.3 }), both = (fn) => { fn(l, -1); fn(r, 1); };
  f.step(); E.pop(0); both((q) => Object.assign(q.mv.now, { x: -2.3, y: 0.85 })); both((q) => q.pop(0.4)); o.pop(0.6); o.fly(1.2, 0.9, { x: 0, y: top + 0.5 }, 0.3); o.to(2.2, 0.12, "", { x: 0.1 }).to(2.32, 0.12, "", { x: -0.1 }).to(2.44, 0.12, "", { x: 0 }); f.word("✗", [0, top + 1.35], { d: 2.3, color: "red", cls: "big" }).t1 = 3.4; o.to(3.2, 0.8, "s", { x: 2.45, y: 1.1 }); both((q) => q.fly(4, 1, { x: 0, y: top }, 0.3)); f.spark([0, top], 5, 0.9); E.glow(5);
  f.step(); both((q, k) => q.to(0.3, 0.12, "", { x: k * 0.05 }).to(0.5, 0.12, "", { x: 0 }).to(0.7, 0.2, "", { x: k * 0.12 }).to(1, 1.2, "s", { x: k * 2.1, y: 0.7, rz: -k * 0.35 })); f.spark([0, top], 0.7, 0.8); E.glow(2.3);
  f.step(); E.to(0.3, 0.5, "", { sx: 1.04 }); const bad = f.poly(body(0.24, -0.2), "red", { at: [0, Y], d: 0.34 }).pop(1, 0.4); E.hide(1, 0.3); bad.glow(1.4); const l2 = f.poly(left, "yellow", { at: [0, 0], d: 0.3 }), r2 = f.poly(right, "orange", { at: [0, 0], d: 0.3 }); [l2, r2].forEach((q) => { Object.assign(q.mv.now, { x: 0, y: 1.3 }); q.pop(1.6).to(2.1, 0.7, "s", { y: top + 0.55 }).to(2.8, 0.12, "", { x: 0.1 }).to(2.92, 0.12, "", { x: -0.1 }).to(3.04, 0.12, "", { x: 0 }); }); f.word("🔥", [-2.2, Y + 0.4], { d: 0.2, cls: "big" }); f.word("✗", [1.3, top + 0.7], { d: 3, color: "red", cls: "big" }); return f.finish();
}
/** Two groups: who is in one, who is in both, who is in any of them. */
export function venn(p, say) {
  const f = new Fig(p, say), R = 1.35, A = [-0.85, -0.1], B = [0.85, -0.1], [na, nb] = p.names || ["A", "B"], cs = ["red", "blue", "violet"], put = [[-1.75, 0.45, 0], [-1.7, -0.6, 0], [-1.05, 0.1, 0], [1.75, 0.45, 1], [1.7, -0.6, 1], [0, 0.4, 2], [0, -0.5, 2]]; f.step(); f.disc(A, R, "red", { op: 0.28, z: 0.02, d: 0.05 }).pop(0); f.ring(A, R, "red").pop(0); f.word(na, [-2.5, 1.45], { d: 0.4, color: "red", cls: "big" });
  f.disc(B, R, "blue", { op: 0.28, z: 0.04, d: 0.05 }).pop(1); f.ring(B, R, "blue").pop(1); f.word(nb, [2.5, 1.45], { d: 1.4, color: "blue", cls: "big" }); const D = put.map(([x, y, c], i) => { const q = f.dot([x, y], cs[c], { r: 0.17, z: 0.2 }).pop(c === 0 ? 0.5 + i * 0.12 : c === 1 ? 1.5 + i * 0.12 : 2.2 + i * 0.08); return q; });
  const lens = (z, c) => { const h = Math.sqrt(R * R - 0.85 * 0.85), a = Math.asin(h / R), P = []; for (let i = 0; i <= 24; i++) { const w = -a + (2 * a * i) / 24; P.push([A[0] + R * Math.cos(w), A[1] + R * Math.sin(w)]); } for (let i = 0; i <= 24; i++) { const w = Math.PI - a + (2 * a * i) / 24; P.push([B[0] + R * Math.cos(w), B[1] + R * Math.sin(w)]); } return f.poly(P, c, { z, d: 0.05, op: 0.75, at: [0, A[1]] }); };
  f.step(); const L = lens(0.07, "violet").pop(0.2); L.glow(0.7); D.slice(5).forEach((q, i) => q.to(0.5 + i * 0.2, 0.3, "b", { s: 1.35 }).glow(1)); D.slice(0, 5).forEach((q) => q.to(0.3, 0.5, "", { s: 0.7 })); f.sum(`${na} ∩ ${nb} = 2`, 1.2);
  f.step(); L.hide(0.1); D.forEach((q, i) => { q.to(0.4 + i * 0.35, 0.25, "b", { s: 1.35 }).glow(0.4 + i * 0.35); f.word(String(i + 1), [put[i][0], put[i][1]], { d: 0.5 + i * 0.35, cls: "ink", z: 0.45 }); }); f.sum(`${na} ∪ ${nb} = 7`, 3.2); return f.finish();
}
/** The radius is laid along the edge of its circle: the angle of one. */
export function radian(p, say) {
  const f = new Fig(p, say), R = 1.45, O = [-1.2, 0.05], one = 180 / Math.PI, arc = (c, a0, z) => { const geo = new T.TorusGeometry(R, 0.07, 10, 120, Math.PI * 2), q = f.piece(f.mesh(geo, c), { x: O[0], y: O[1], z, v: 1, rz: a0 * RAD, dr: 0 }); q.shape = (g) => geo.setDrawRange(0, Math.round(120 * g("dr")) * 6); return q; };
  // the triangles of a torus run ring by ring; sorted along the arc they can be drawn little by little
  const along = (q) => { const g = q.obj.geometry, I = g.index.array, N = []; for (let i = 0; i < 120; i++) for (let j = 0; j < 10; j++) { const k = (j * 120 + i) * 6; for (let n = 0; n < 6; n++) N.push(I[k + n]); } g.setIndex(N); q.shape = (h) => g.setDrawRange(0, Math.round(120 * h("dr")) * 60); return q; };
  f.step(); f.ring(O, R, "ink").pop(0); f.dot(O, "ink").pop(0.2); const r = f.bar(O, add(O, [R, 0]), "red", { r: 0.07, z: 0.16 }).draw(0.6, 0.8); r.glow(1.5); f.word("r", add(O, [R / 2, -0.26]), { d: 1.4, color: "red", cls: "big" });
  f.step(); const e = add(O, [R, 0]), s = f.bar(O, e, "red", { r: 0.07, z: 0.2 }); s.draw(0, 0.1); s.to(0.3, 0.9, "s", { x: e[0] + 0.12, y: e[1], bx: e[0] + 0.12, by: e[1] + R }); const w = along(arc("red", 0, 0.14)); s.hide(1.5, 0.5); w.to(1.4, 0.9, "s", { dr: 1 / (2 * Math.PI) }); w.glow(2.4); f.bar(O, add(O, dir(one, R)), "red", { r: 0.05, z: 0.14 }).draw(2.4, 0.5); f.wedge(O, 0, one, "yellow", { R: 0.72, text: "1 rad" }).pop(2.9); f.word("r", add(O, dir(one / 2, R + 0.28)), { d: 2.5, color: "red", cls: "big" }); f.sum("1 rad = 57.3°", 3.4);
  f.step(); f.last.t1 = f.T; const cs = ["blue", "green", "orange", "violet", "yellow", "pink"], full = 2 * Math.PI; for (let i = 1; i < 7; i++) { const q = along(arc(cs[i - 1], one * i, 0.14)); q.to(0.2 + i * 0.4, 0.4, "s", { dr: Math.min(1, full - i) / full }); if (i < 6) f.word(String(i + 1), add(O, dir(one * (i + 0.5), R + 0.28)), { d: 0.5 + i * 0.4 }); } f.sum("2π = 6.28 rad = 360°", 3.4); return f.finish();
}
export default { ray, layers, enzyme, venn, radian };
