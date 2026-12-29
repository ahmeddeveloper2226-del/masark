// What cannot be held in the hand: light round a thing, streams, sparks, heat, arrows, words.
import { Builder, RAD, T, V, clamp, col, curve, glowTex, halo, lerp, mat, rnd, smooth } from "./kit.js";

const M4 = new T.Matrix4(), Q = new T.Quaternion(), S = V(), P = V(), D = V(), UP = V(0, 1, 0), HID = new T.Matrix4().makeScale(0, 0, 0);
export const lit = (c, k = 0.85) => new T.MeshStandardMaterial({ color: col(c), emissive: col(c), emissiveIntensity: k * 0.55, roughness: 0.35 });
/** Many small pieces drawn at once. */
export class Swarm {
  constructor(geo, material, max) { this.m = new T.InstancedMesh(geo, material, max); this.m.frustumCulled = false; this.m.castShadow = false; this.max = max; for (let i = 0; i < max; i++) this.m.setMatrixAt(i, HID); }
  set(i, x, y, z, s, dir) { if (s <= 0.001) { this.m.setMatrixAt(i, HID); return; } if (dir) Q.setFromUnitVectors(UP, D.copy(dir).normalize()); else Q.identity(); this.m.setMatrixAt(i, M4.compose(P.set(x, y, z), Q, Array.isArray(s) ? S.set(...s) : S.setScalar(s))); }
  done() { this.m.instanceMatrix.needsUpdate = true; }
}
/** An effect: { obj, t0, t1, at(t, k) } where k runs from 0 to 1 over its life. */
const rim = new Map();
function rimMat(c) {
  if (!rim.has(c)) {
    const m = new T.MeshBasicMaterial({ color: col(c), side: T.BackSide, toneMapped: false }); m.onBeforeCompile = (s) => { s.uniforms.fat = m.userData.fat; s.vertexShader = "uniform float fat;\n" + s.vertexShader.replace("#include <project_vertex>", "#include <project_vertex>\n vec4 nn = projectionMatrix * vec4(normalize(normalMatrix * normal), 0.0); gl_Position.xy += normalize(nn.xy + 1e-5) * fat * gl_Position.w * vec2(projectionMatrix[0][0] / projectionMatrix[1][1], 1.0);"); };
    m.userData.fat = { value: 0.014 }; rim.set(c, m);
  }
  return rim.get(c);
}
/** A bright line all round a thing, and light behind it. */
export function outline(node, c) {
  const list = []; node.traverse((m) => { if (m.isMesh && !m.isInstancedMesh && !m.userData.rim && !m.material.transparent && !m.userData.own) list.push(m); });
  const made = list.map((m) => { const r = new T.Mesh(m.geometry, rimMat(c)); r.userData.rim = true; r.visible = false; m.add(r); return r; });
  return { show(on) { for (const r of made) r.visible = on; } };
}
export const breathe = (t) => { for (const m of rim.values()) m.userData.fat.value = 0.013 + 0.0045 * Math.sin(t * 4); };

export function sparks(c, size, seed = 1) {
  const n = 16, q = rnd(seed), dirs = Array.from({ length: n }, (_, i) => { const a = (i / n) * 6.2832 + q() * 0.3, u = q() * 1.2 - 0.5; return V(Math.cos(a), Math.sin(a) * 0.9 + 0.12, u * 0.6).normalize(); }), w = new Swarm(new T.CapsuleGeometry(0.5, 1.6, 3, 6), lit(c, 1.6), n);
  return { obj: w.m, len: 0.65, at(t, k) { const r = size * (0.35 + 1.15 * (1 - (1 - k) ** 3)), s = size * 0.085 * (1 - k) * (k < 0.08 ? k / 0.08 : 1); dirs.forEach((d, i) => w.set(i, d.x * r, d.y * r, d.z * r, s * (i % 2 ? 1 : 0.65), d)); w.done(); } };
}
export function puff(c, size, seed = 1) {
  const n = 12, q = rnd(seed), dirs = Array.from({ length: n }, (_, i) => { const a = (i / n) * 6.2832 + q(); return V(Math.cos(a), Math.sin(a), q() * 1.2 - 0.6); }), w = new Swarm(new T.SphereGeometry(1, 10, 8), new T.MeshStandardMaterial({ color: col(c), roughness: 0.9, transparent: true, opacity: 0.75, depthWrite: false }), n);
  return { obj: w.m, len: 0.7, at(t, k) { const r = size * (0.2 + 0.75 * (1 - (1 - k) ** 2)); dirs.forEach((d, i) => w.set(i, d.x * r, d.y * r, d.z * r, size * 0.26 * Math.sin(Math.PI * Math.min(1, k * 1.02 + 0.02)) * (0.7 + (i % 3) * 0.2))); w.done(); } };
}
/** A stream of small balls (or rays of light) that runs from a to b as long as it is there. from and to are asked every time: both may move. */
export function stream(from, to, c, o = {}) {
  const n = 26, w = new Swarm(o.ray ? new T.CapsuleGeometry(0.5, 2.4, 3, 6) : new T.SphereGeometry(1, 12, 9), lit(c, o.ray ? 1.8 : 1), n), a = V(), b = V(), m = V(), p = V(), d = V();
  return { obj: w.m, at(t) {
    from(a); to(b); const L = a.distanceTo(b), k = clamp(Math.round(L / 0.42), 3, n), arc = o.ray ? 0 : Math.min(0.9, L * 0.16); m.addVectors(a, b).multiplyScalar(0.5); m.y += arc; const sp = 1.5 / Math.max(L, 0.8);
    for (let i = 0; i < n; i++) { if (i >= k) { w.set(i, 0, 0, 0, 0); continue; } const u = (((i / k + t * sp) % 1) + 1) % 1, v = 1 - u; p.set(v * v * a.x + 2 * u * v * m.x + u * u * b.x, v * v * a.y + 2 * u * v * m.y + u * u * b.y, v * v * a.z + 2 * u * v * m.z + u * u * b.z); d.set(v * (m.x - a.x) + u * (b.x - m.x), v * (m.y - a.y) + u * (b.y - m.y), v * (m.z - a.z) + u * (b.z - m.z)); const e = smooth(Math.min(u, v) * 7), z = (o.size || (o.ray ? 0.13 : 0.1)) * e * (o.grown ? o.grown(t) : 1); w.set(i, p.x + (o.ray ? ((i % 3) - 1) * 0.12 : 0), p.y, p.z, o.ray ? z * 0.6 : z * (0.8 + (i % 3) * 0.2), o.ray ? d : null); } w.done();
  } };
}
/** Hot air going up, or snow coming down, round a thing of this width and height. */
export function weather(kind, wide, high) {
  const n = 14, q = rnd(7), R = Array.from({ length: n }, () => [q() - 0.5, q(), q() - 0.5, 0.6 + q() * 0.6]), hot = kind === "heat";
  const w = new Swarm(hot ? new T.SphereGeometry(1, 8, 6) : new T.OctahedronGeometry(1, 0), hot ? lit("#ff7a2b", 1.8) : lit("#d8f3ff", 1), n);
  return { obj: w.m, at(t) { R.forEach(([x, u, z, s], i) => { const k = (u + t * 0.55 * s) % 1, y = hot ? k : 1 - k; w.set(i, x * wide * 1.15 + Math.sin(t * 3 + i) * 0.05, y * (high + 0.5), z * wide * 0.8 + wide * 0.25, 0.055 * s * Math.sin(Math.PI * k) * (0.6 + Math.min(1.6, wide) * 0.45)); }); w.done(); } };
}
const arrowGeo = {};
/** A thick arrow from a to b that grows out of its foot. */
export function arrow(c, r = 0.07) {
  const g = new T.Group(), m = lit(c, 0.7), rod = new T.Mesh((arrowGeo.rod ||= new T.CylinderGeometry(1, 1, 1, 16).translate(0, 0.5, 0)), m), tip = new T.Mesh((arrowGeo.tip ||= new T.ConeGeometry(1, 1, 20).translate(0, 0.5, 0)), m); rod.castShadow = tip.castShadow = true; g.add(rod, tip);
  return { obj: g, put(a, b, k = 1) { D.subVectors(b, a); const L = D.length() * k, h = Math.min(L * 0.5, r * 4.6); g.visible = L > 0.02; if (!g.visible) return; g.position.copy(a); g.quaternion.setFromUnitVectors(UP, D.normalize()); rod.scale.set(r, Math.max(0.001, L - h * 0.9), r); tip.position.y = L - h; tip.scale.set(r * 2.5, h, r * 2.5); } };
}
export function rod(c, r = 0.035) {
  const m = new T.Mesh((arrowGeo.rod ||= new T.CylinderGeometry(1, 1, 1, 16).translate(0, 0.5, 0)), new T.MeshStandardMaterial({ color: col(c), roughness: 0.4 })); m.castShadow = true;
  return { obj: m, put(a, b, k = 1) { D.subVectors(b, a); const L = D.length() * k; m.visible = L > 0.01; if (!m.visible) return; m.position.copy(a); m.quaternion.setFromUnitVectors(UP, D.normalize()); m.scale.set(r, L, r); } };
}
/** A flat ring of light on the ground. */
export function floorRing(c) { const m = new T.Mesh((arrowGeo.ring ||= new T.RingGeometry(0.86, 1, 48).rotateX(-Math.PI / 2)), new T.MeshBasicMaterial({ color: col(c), transparent: true, opacity: 0.85, depthWrite: false, toneMapped: false })); m.renderOrder = 1; return m; }
export const glowBack = (c, size) => { const h = halo(c, size); h.material.blending = T.NormalBlending; h.material.opacity = 0.75; h.renderOrder = -1; h.material.toneMapped = false; return h; };
