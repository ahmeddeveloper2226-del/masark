// The stage itself: light, camera, words on the picture, and the talk with the page that shows it.
import { RAD, T, V, clamp, col, lerp, smooth } from "./kit.js";
import { RoomEnvironment } from "./vendor/RoomEnvironment.js";
import { Film } from "./film.js";
import { FONT } from "./models.js";
import { build } from "./figures.js";

const FOV = 30, tan = Math.tan((FOV / 2) * RAD);
export class Stage {
  constructor(box, o = {}) {
    this.box = box; const c = (this.canvas = document.createElement("canvas")); box.append(c); this.o = o;
    const r = (this.r = new T.WebGLRenderer({ canvas: c, antialias: true, powerPreference: "high-performance", preserveDrawingBuffer: !!o.keep })); r.shadowMap.enabled = true; r.shadowMap.type = T.PCFSoftShadowMap; r.toneMapping = T.NeutralToneMapping; r.toneMappingExposure = 1.02;
    this.scene = new T.Scene(); const pm = new T.PMREMGenerator(r); this.scene.environment = pm.fromScene(new RoomEnvironment(), 0.04).texture; pm.dispose(); this.cam = new T.PerspectiveCamera(FOV, 1.5, 0.05, 160);
    const sun = (this.sun = new T.DirectionalLight("#fff", 3)); sun.castShadow = true; sun.shadow.mapSize.set(1024, 1024); sun.shadow.bias = -0.0006; sun.shadow.normalBias = 0.03; sun.shadow.radius = 3; this.scene.add(sun, sun.target); this.fill = new T.HemisphereLight("#dff2ff", "#c9b28a", 0.5); this.scene.add(this.fill);
    this.words = document.createElement("div"); this.words.className = "words"; this.veil = document.createElement("div"); this.veil.className = "veil"; box.append(this.words, this.veil); this.yaw = this.pitch = 0; this.t = 0; this.playing = false; this.drag();
    this.fit(); new ResizeObserver(() => { this.fit(); this.draw(); }).observe(box); c.addEventListener("webglcontextlost", (e) => { e.preventDefault(); this.say({ lost: true }); });
  }
  fit() { const w = Math.max(40, this.box.clientWidth), h = Math.max(40, this.box.clientHeight), d = Math.min(this.o.ratio || 2, window.devicePixelRatio || 1); this.r.setPixelRatio(d); this.r.setSize(w, h); this.cam.aspect = w / h; this.cam.updateProjectionMatrix(); this.w = w; this.h = h; this.words.style.fontSize = clamp(w / 27, 11, 26) + "px"; }
  say(m) { (this.o.say || (() => {}))(m); }
  drag() {
    let on = null; const c = this.box; c.addEventListener("pointerdown", (e) => { on = { x: e.clientX, y: e.clientY, a: this.yaw, b: this.pitch, moved: 0 }; }); window.addEventListener("pointermove", (e) => { if (!on) return; const dx = e.clientX - on.x, dy = e.clientY - on.y; on.moved = Math.max(on.moved, Math.hypot(dx, dy)); if (on.moved > 6) this.turn(on.a - dx * 0.35, on.b + dy * 0.25); });
    window.addEventListener("pointerup", () => { if (on && on.moved <= 6 && this.o.tap) this.toggle(); on = null; });
  }
  turn(yaw, pitch) { this.yaw = clamp(yaw, -75, 75); this.pitch = clamp(pitch, -12, 55); if (!this.playing) this.draw(); }
  load(p) {
    this.unload(); const show = p.kind === "film" ? new Film({ shots: p.params.shots, say: p.say }) : build(p); this.show = show; this.scene.add(show.root); this.t = 0; this.yaw = this.pitch = 0; this.step = -1; this.views = null; this.tagEls = new Map(); this.words.textContent = ""; this.say({ ready: true, steps: show.steps, total: show.total }); this.draw(); return show;
  }
  unload() { if (!this.show) return; this.scene.remove(this.show.root); this.show.root.traverse((m) => { if (m.isInstancedMesh) m.dispose(); if (m.userData.own) { m.geometry?.dispose(); m.material?.map?.dispose(); } }); this.show = null; }
  play() { if (!this.show || this.playing) return; if (this.t >= this.show.total - 0.05) this.t = 0; this.playing = true; this.last = 0; this.say({ playing: true }); const go = (n) => { if (!this.playing) return; if (this.last) this.t += Math.min(0.1, (n - this.last) / 1000) * (this.rate || 1); this.last = n; if (this.t >= this.show.total) { this.t = this.show.total; this.draw(); this.playing = false; this.say({ playing: false, ended: true }); return; } this.draw(); requestAnimationFrame(go); }; requestAnimationFrame(go); }
  pause() { if (this.playing) { this.playing = false; this.say({ playing: false }); } }
  toggle() { this.playing ? this.pause() : this.play(); }
  seek(t) { this.t = clamp(t, 0, this.show?.total ?? 0); this.last = 0; this.draw(); }

  // ---------------------------------------------------------------- the camera
  view(f) {
    if (f.view && f.at === this.cam.aspect) return f.view; const b = f.box, top = f.mode === "map", el = f.el ?? (top ? 50 : f.mode === "ground" || f.mode === "counter" ? 9 : f.mode === "sea" ? 7 : 6), pad = f.pad ?? 1.13, w = Math.max(b.max.x - b.min.x, 1.5), h = Math.max((top ? (b.max.z - b.min.z) * 0.8 + (b.max.y - b.min.y) * 0.6 : b.max.y - b.min.y) + 0.3, 1.45), c = b.getCenter(V());
    const dist = Math.max(h / 2 / tan, w / 2 / (tan * this.cam.aspect)) * pad + (top ? 0 : (b.max.z - b.min.z) / 2 + 0.35); c.y -= top || f.flat ? 0 : 0.06 * h; f.at = this.cam.aspect; return (f.view = { c, dist, el });
  }
  camera(t) {
    const F = this.show.frames; let i = 0; F.forEach((f, k) => { if (t >= f.t) i = k; }); let f = F[i], dive = null; if (f.dive) { dive = f; i--; while (i > 0 && F[i].dive) i--; f = F[i]; }
    const a = this.view(f), c = a.c.clone(); let { dist, el } = a; if (!f.cut && i > 0 && !F[i - 1].dive) { const p = this.view(F[i - 1]), k = smooth((t - f.t) / 1.1); c.lerpVectors(p.c, a.c, k); dist = lerp(p.dist, a.dist, k); el = lerp(p.el, a.el, k); }
    dist *= lerp(1.07, 1, smooth((t - f.t) / 3.2)); let yaw = (f.yaw ?? 0) + Math.sin(t * 0.33 + 0.6) * (f.drift ?? 4.5), pitch = el + Math.sin(t * 0.27) * 0.8;
    for (const [t0, t1, o, by] of this.show.lean || []) if (t > t0 && t < t1) { const k = smooth((t - t0) / 0.45) * smooth((t1 - t) / 0.45), p = o.node ? o.node.position.clone().setY(o.node.position.y + o.h / 2) : o; c.lerp(p, 0.16 * k); dist *= 1 - (by ?? 0.07) * k; }
    if (dive) { const k = clamp((t - dive.t) / dive.dur), o = dive.dive; c.lerp(o.node ? V(o.x, o.cy, o.z) : o, smooth(k * 1.4)); dist = lerp(dist, 0.6, k * k); }
    let sx = 0, sy = 0; for (const q of this.show.quake || []) { const u = t - q; if (u > 0 && u < 0.4) { const k = (1 - u / 0.4) * 0.05; sx = Math.sin(u * 90) * k; sy = Math.cos(u * 77) * k; } }
    yaw = (yaw + this.yaw) * RAD; pitch = clamp(pitch + this.pitch, 1.5, 84) * RAD; const free = this.show.set?.free; this.cam.position.set(c.x + Math.sin(yaw) * Math.cos(pitch) * dist + sx, c.y + Math.sin(pitch) * dist + sy, c.z + Math.cos(yaw) * Math.cos(pitch) * dist); if (!free && this.cam.position.y < 0.12) this.cam.position.y = 0.12; this.cam.lookAt(c); this.cam.updateMatrixWorld(); this.eye = { c, dist };
  }
  draw() {
    const s = this.show; if (!s) return; const t = this.t; s.update(t); this.camera(t); const p = s.set || {}, { c, dist } = this.eye;
    this.scene.fog = p.fog || null; this.scene.environmentIntensity = p.env ?? 0.5; this.sun.intensity = p.sun ?? 2.6; this.sun.color.set(p.tint || "#fff4e2"); this.fill.intensity = p.dark ? 0.5 : 0.35; this.fill.color.set(p.fill || "#dff2ff");
    const R = clamp(dist * 0.62, 2, 13), q = this.sun.shadow.camera; this.sun.target.position.copy(c); this.sun.position.set(c.x + 4.2, c.y + 9, c.z + 6.5); if (Math.abs(q.right - R) > 0.05 * R) { q.left = q.bottom = -R; q.right = q.top = R; q.near = 0.5; q.far = 34; q.updateProjectionMatrix(); }
    this.r.render(this.scene, this.cam); this.write(t); this.veil.style.opacity = s.fade.at("o", t).toFixed(3); let n = 0; s.steps.forEach((x, i) => { if (t >= x - 0.001) n = i; }); if (n !== this.step) { this.step = n; this.say({ step: n }); }
  }
  /** Names stand at the foot of their thing and keep out of each other's way. */
  write(t) {
    const all = [], v = V(); for (const g of this.show.tags || []) {
      let el = this.tagEls.get(g); const on = t >= g.t0 && t < g.t1 && (!g.a || g.a.node.visible); if (!el) { if (!on) continue; el = document.createElement("span"); el.textContent = g.text; el.dir = "auto"; if (g.cls) el.className = g.cls; if (g.color) el.style.setProperty("--c", "#" + col(g.color).getHexString()); this.words.append(el); this.tagEls.set(g, el); }
      el.style.display = on ? "" : "none"; if (!on) continue; if (g.html != null && el.textContent !== g.html) el.textContent = g.html; if (g.p) (typeof g.p === "function" ? v.copy(g.p(t)) : v.copy(g.p)); else v.set(g.a.node.position.x, g.a.node.position.y - 0.04, g.a.node.position.z + Math.min(0.5, g.a.d / 2)); v.project(this.cam); el.style.opacity = smooth((t - g.t0) / 0.3) * smooth((g.t1 - t) / 0.25);
      all.push({ el, x: (v.x * 0.5 + 0.5) * this.w, y: (-v.y * 0.5 + 0.5) * this.h + (g.p ? 0 : el.offsetHeight * 0.75), w: el.offsetWidth, h: el.offsetHeight, fix: !!g.fix });
    }
    all.sort((a, b) => a.y - b.y); for (const a of all) { a.x = clamp(a.x, a.w / 2 + 4, this.w - a.w / 2 - 4); a.y = clamp(a.y, a.h / 2 + 3, this.h - a.h / 2 - 3); } for (let k = 0; k < 4; k++) for (let i = 0; i < all.length; i++) for (let j = i + 1; j < all.length; j++) { const a = all[i], b = all[j], ox = (a.w + b.w) / 2 + 3 - Math.abs(a.x - b.x), oy = (a.h + b.h) / 2 + 2 - Math.abs(a.y - b.y); if (ox > 0 && oy > 0) { if (oy <= ox) { const s = b.y >= a.y ? 1 : -1; a.y -= (s * oy) / 2; b.y += (s * oy) / 2; } else { const s = b.x >= a.x ? 1 : -1; a.x -= (s * ox) / 2; b.x += (s * ox) / 2; } } }
    for (const a of all) a.el.style.transform = `translate(${(clamp(a.x, a.w / 2 + 2, this.w - a.w / 2 - 2) - a.w / 2).toFixed(1)}px,${(clamp(a.y, a.h / 2 + 2, this.h - a.h / 2 - 2) - a.h / 2).toFixed(1)}px)`;
  }
}
export const CSS = `.stage{position:relative;overflow:hidden;background:#062a31}.stage canvas{display:block;width:100%;height:100%}.words,.veil{position:absolute;inset:0;pointer-events:none}.veil{background:#062a31;opacity:0}
.words{font-family:${FONT};font-weight:700;color:#fff;line-height:1.25}.words span{position:absolute;left:0;top:0;padding:.12em .6em .18em;border-radius:99px;background:rgba(6,42,49,.86);white-space:nowrap;box-shadow:0 1px 6px rgba(0,0,0,.25)}
.words .bare{background:none;box-shadow:none;padding:0;text-shadow:0 0 6px #062a31,0 0 3px #062a31,0 1px 2px #062a31;color:var(--c,#fff);font-size:1.25em;font-weight:800}.words .big{font-size:1.5em;background:rgba(6,42,49,.9)}.words .ink{background:none;box-shadow:none;padding:0;color:var(--c,#0b3b43);font-size:1.12em;font-weight:800;text-shadow:0 0 3px rgba(255,253,247,.9),0 0 6px rgba(255,253,247,.7)}.words .word{font-size:1.4em}.words .chip{background:var(--c);color:#062a31}`;
