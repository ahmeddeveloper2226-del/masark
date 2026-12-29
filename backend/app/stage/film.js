// A film: the same words that direct the flat pictures, played by real things in a real place. Everything is worked out once, then any moment can be looked at.
import { Moves, RAD, T, V, clamp, lerp, rnd, smooth } from "./kit.js";
import { COLOURS, DRAWN, make, many, tone } from "./models.js";
import "./things.js";
import { slice } from "./things.js";
import { place as setUp } from "./places.js";
import * as fx from "./fx.js";

const UX = 0.856, UY = 0.794, AIR = new Set(["sky", "space", "inside", "body"]), ROOMS = new Set(["kitchen", "lab"]), INSIDE = /^(ring|frame|tank|tube|cell|coil)$/;
const AS = { money: "💰", coin: "🪙", tree: "🌳", sun: "☀️", earth: "🌍", moon: "🌕", water: "💧", fire: "🔥", house: "🏠", car: "🚗", book: "📖", heart: "❤️", cloud: "☁️", battery: "🔋", flag: "🚩", clock: "⏰", ship: "🚢", factory: "🏭", brain: "🧠", star: "⭐", electron: "charge-", proton: "charge+", particle: "dot", atom: "ball", molecule: "ball", box: "block", arrow: "dot" };
const paint = (c, own) => tone(c, own), isAt = (a) => Array.isArray(a) && typeof a[0] === "number";
const mid = (y) => (199 - (28 + clamp(y, 0, 5.6) * 28.6)) / 36;      // how high the middle of a thing was in the flat picture

class Actor {
  constructor(name, look, spec, m, film) {
    this.name = name; this.look = look; this.spec = spec; this.m = m; this.film = film; this.w = m.w; this.h = m.h; this.d = m.d; this.k = 1; this.riders = []; this.seat = null; this.ev = []; this.fly = false; this.born = 0; this.gone = 1e9; this.seed = (film.count = (film.count || 0) + 1) * 1.7;
    this.mv = new Moves({ v: 0, lv: m.info.start ?? 0.6 }); this.info = m.info;
    this.node = new T.Group(); this.tilt = new T.Group(); this.face = new T.Group(); this.node.add(this.tilt); this.tilt.add(this.face); this.face.add(m.obj); this.tilt.position.y = m.h / 2; this.face.position.y = -m.h / 2; this.node.visible = false; this.glows = [];
    this.people = m.person ? m.all || [m] : null; this.legs = m.info.legs || m.person; this.sided = !!m.info.faces;
  }
  get x() { return this.mv.now.x; } get y() { return this.mv.now.y; } get z() { return this.mv.now.z; }
  get cy() { return this.y + this.h / 2; }
}

export class Film {
  constructor(spec) {
    this.root = new T.Group(); this.actors = []; this.fx = []; this.sets = []; this.steps = []; this.frames = []; this.known = {}; this.on = {}; this.lines = []; this.tags = []; this.fade = new Moves({ o: 0 }); this.quake = [];
    const shots = spec.shots, say = spec.say || []; let t = 0, scene = null;
    shots.forEach((s, i) => {
      this.steps.push(t); let d = t; const fresh = i === 0 || s.place || s.zoom;
      if (fresh) {
        if (i) { const cut = s.zoom ? 0.95 : 0.42; if (s.zoom && this.on[s.zoom]) this.dive = { t, a: this.on[s.zoom] }, this.frames.push({ t, dive: this.on[s.zoom], dur: cut }); this.fade.to(t + cut - 0.3, 0.26, "l", { o: 1 }).to(t + cut + 0.08, 0.35, "l", { o: 0 }); d = t + cut; this.clear(d); }
        const span = [s]; for (let k = i + 1; k < shots.length && !shots[k].place && !shots[k].zoom; k++) span.push(shots[k]);
        scene = this.open(s.zoom && !s.place ? "inside" : s.place || "plain", span, d); d += 0.15;
      }
      d = this.play(s, d, shots.slice(i + 1)); this.frame(i, t, d, fresh);
      const read = 1 + String(say[i] || "").split(/\s+/).length * 0.36; t = Math.max(d + 0.5, t + read);
    });
    this.total = t + 0.4; this.sets.forEach((s, i) => (s.t1 = this.sets[i + 1]?.t0 ?? 1e9));
  }
  // ---------------------------------------------------------------- the place and its measures
  open(name, span, d) {
    const spec = Object.assign({}, ...span.map((s) => s.put || {})), own = Object.values(spec).some((p) => /^(table|stairs|plank)/.test(p.is) || p.is === "🚪"), sun = Object.values(spec).some((p) => /☀|🌞/.test(p.is));
    const mode = AIR.has(name) ? "air" : name === "map" ? "map" : name === "sea" ? "sea" : name === "plain" ? "plain" : ROOMS.has(name) && !own ? "counter" : "ground";
    const models = new Map(), rows = []; let ratio = [], needX = 0, needY = 0; const all = [];
    this.kids = span.some((s) => Object.values(s.put || {}).some((q) => /[\u{1F466}-\u{1F469}\u{1F9D1}-\u{1F9D3}\u{1F474}-\u{1F47A}]|person/u.test(q.is)));
    span.forEach((s) => { const here = []; for (const [n, p] of Object.entries(s.put || {})) { const m = this.model(p, mode); models.set(p, m); if (isAt(p.at)) { here.push([p, m]); all.push(p.at[1]); const old = this.old(p); ratio.push(m.w / old); } } rows.push(here); });
    span.forEach((s) => (s.do || []).forEach((o) => isAt(o.to) && all.push(o.to[1])));
    for (const h of rows) for (let i = 0; i < h.length; i++) for (let j = i + 1; j < h.length; j++) {
      const [[p, a], [q, b]] = [h[i], h[j]], dx = Math.abs(p.at[0] - q.at[0]), dy = Math.abs(p.at[1] - q.at[1]), back = (a.info.back || 0) !== (b.info.back || 0);
      if (dx >= 1.2 && dy < 1.3 && !(back && mode !== "plain" && mode !== "air")) needX = Math.max(needX, ((a.w + b.w) / 2) * 1.08 / (dx * UX));
      if (dy >= 1 && dx < 1.4) needY = Math.max(needY, ((a.h + b.h) / 2) * 1.08 / (dy * UY));
    }
    const wide = (m) => (m.w * 36) / 30.8; this.alone = new Set(span.flatMap((s) => { const e = Object.values(s.put || {}).filter((p) => isAt(p.at)); return e.filter((p) => { const m = models.get(p); if (m.info.air || m.info.sun || m.info.plane || p.at[1] < 2.6 || DRAWN.has(String(p.is).split(":")[0]) && !/^(block|tank|tube|bar|table|wall)$/.test(p.is) || (s.do || []).some((o) => s.put[o.who] === p && (o.does === "fall" || (isAt(o.to) && Math.abs(o.to[1] - p.at[1]) > 0.5)))) return false; return !e.some((q) => q !== p && Math.abs(q.at[0] - p.at[0]) < (wide(m) + wide(models.get(q))) / 2.4); }); }));
    const mean = ratio.length ? ratio.reduce((a, b) => a + b, 0) / ratio.length : 1, one = all.length && Math.max(...all) - Math.min(...all) <= 0.75;
    const sx = clamp(Math.max(needX, Math.min(mean, 1.3) * 0.92), 0.62, mode === "map" ? 1.25 : 1.95), sy = clamp(Math.max(needY, Math.min(sx, 1.3) * 0.9), 0.7, 1.7);
    const foot = new Map(); span.forEach((s) => { const e = Object.values(s.put || {}); for (const p of e) if (/^plank/.test(p.is) && isAt(p.at)) { const f = e.find((q) => q !== p && isAt(q.at) && Math.abs(q.at[0] - p.at[0]) < 0.8 && q.at[1] > p.at[1] && q.at[1] < p.at[1] + 1.8); if (f) foot.set(p, { h: models.get(f).h, y: f.at[1] }); } });
    const set = setUp(name, { bare: own || mode === "ground", sun }); set.t0 = d; set.obj.visible = false; this.root.add(set.obj); this.sets.push(set);
    return (this.sc = { name, mode, foot, sx: mode === "plain" || mode === "air" ? Math.max(sx, sy * 0.8) : sx, sy, one, models, set, top: mode === "counter" ? set.top : 0, low: Math.max(...all, 3) });
  }
  old(p) { const n = p.n || 1, z = { small: 0.65, big: 1.55, huge: 2.1 }[p.size] || 1; const m = String(p.is).split(":")[0]; if (DRAWN.has(m) || m === "atom" || m === "molecule") return Math.max(0.3, (this.sc_w ||= {})[p.is + z + n] ||= many(p.is, n, { size: p.size }).w); return (n === 1 ? 1.16 : n <= 4 ? 0.84 * Math.min(n, 4) : 0.68 * 4) * z; }
  model(p, mode) {
    const look = AS[String(p.is).toLowerCase()] || p.is, m = many(look, p.n || 1, { c: p.color, size: p.size, flat: mode === "plain" || mode === "air" }), one = m.all?.[0] || m, big = Math.max(one.w, one.h), least = (p.size === "small" ? 0.7 : 1) * (this.kids ? 0.66 : 1.05);
    if (!isAt(p.at) || big >= least || one.person || DRAWN.has(String(look).split(":")[0]) || m.info.hand) return m; const z = Math.min(1.8, least / big); m.w *= z; m.h *= z; m.d *= z; m.k *= z; for (const q of m.all || [m]) { q.obj.scale.multiplyScalar(z); if (q.home) { q.home = q.home.map((v) => v * z); q.obj.position.set(...q.home); } } return m;
  }
  /** Where the foot of the thing comes to be. */
  spot(at, a) {
    const c = this.sc; if (typeof at === "string") at = ["by", at];
    if (at && !Array.isArray(at)) at = [at.x, at.y];
    if (typeof at?.[0] === "string") {
      const b = this.get(at[1]); if (!b) return { x: a.x, y: a.y, z: a.z }; const seat = b.info.seat, k = b.m.k * b.k * (b.m.all ? 0.86 : 1);
      if (at[0] === "on" && b.people && !b.info.seat) { const s = b.people[0].scale, z = Math.min(1, 0.75 / Math.max(a.w, 0.01)); if (z < 1 && a.at0 == null) { a.k *= z; a.w *= z; a.h *= z; a.d *= z; } a.at0 = 1; a.fly = true; if (!b.ev.some((e) => e.k === "hold" && e.b === a)) b.ev.push({ k: "hold", t0: 0, t1: 1e9, b: a }); return { x: b.x + 0.3 * s + a.w / 2, y: b.y + 0.82 * s, z: b.z + 0.05, seat: b }; } // nobody carries things on the head
      if (at[0] === "on") { const y = seat && !seat.in ? seat.y * k : seat?.high ? seat.y * k : b.h; return { x: b.x, y: b.y + y - 0.005, z: b.z + (b.person ? 0 : 0), seat: b, in: seat?.high }; }
      if (at[0] === "in") { if (seat?.in) { const hold = INSIDE.test(b.look); return { x: b.x, y: hold ? b.cy - a.h / 2 : b.y + seat.y * k, z: b.z, seat: b, in: 1 }; } if (INSIDE.test(b.look)) return { x: b.x, y: b.cy - a.h / 2, z: b.z + 0.15, seat: b, in: 1 }; if (b.info.cabin) return { x: b.x + 0.1, y: b.y + b.info.cabin.y * k, z: b.z + b.info.cabin.z * k, seat: b }; if (b.info.vehicle && a.people) return { x: b.x - 0.1, y: b.y + 0.18, z: b.z, seat: b, sit: 1 }; return { x: b.x, y: a.fly || b.fly ? b.cy - a.h / 2 : b.y, z: b.z + b.d / 2 + a.d / 2 + 0.06, seat: b }; }
      if (at[0] === "under") { if (b.y > a.h * 0.8 || c.mode === "plain" || c.mode === "air") return { x: b.x, y: Math.max(this.floor(a), b.y - a.h - 0.12), z: b.z }; return { x: b.x + 0.25, y: b.y, z: b.z + Math.min(b.d / 2, 0.7) + a.d / 2 + 0.1 }; }
      const left = a.born && a.placed ? a.x < b.x : b.x > 0.6, x = b.x + (left ? -1 : 1) * (b.w / 2 + a.w / 2 + (a.people ? 0.16 : 0.07)); return { x, y: a.fly || b.fly ? (b.fly && !a.legs ? b.cy - a.h / 2 : a.y) : b.y, z: b.info.back ? b.z + Math.min(b.d / 2, 0.8) + 0.3 : b.z };
    }
    const [x, y] = at || [5, 3], X = (clamp(x, 0.2, 9.8) - 5) * UX * c.sx, info = a.info, own = mid(y);
    if (/^plank/.test(a.look) && c.foot.has(a.spec) && at === a.spec.at) { const f = c.foot.get(a.spec); a.pivot = 1; return { x: X, y: (c.mode === "counter" ? c.top : c.mode === "air" ? mid(f.y) - f.h / 2 : 0) + f.h, z: 0 }; }
    for (const b of Object.values(this.on)) if (b.pivot && b !== a && !info.building) { const by = b.spec.at[1]; if (Math.abs(X - b.x) < 0.8 && y > by && y < by + 1.8) return { x: b.x, y: b.y - a.h, z: 0 }; if (Math.abs(X - b.x) < b.w / 2 + 0.1 && y < by && y > by - 2.6) return { x: clamp(X, b.x - b.w / 2 + a.w / 2, b.x + b.w / 2 - a.w / 2), y: b.y + b.h, z: 0, seat: b }; }
    if (c.mode === "map") return { x: X, y: info.air ? 0.5 : 0, z: (-own + 2.3) * 1.18 };
    if (c.mode === "air") return { x: X, y: 2.3 + (own - 2.3) * c.sy - a.h / 2, z: 0, fly: 1 };
    const up = (own) => own * Math.max(1, c.sy) - a.h / 2;
    if (c.mode === "sea") { const S = c.set.water; if ((y < 2.3 && !INSIDE.test(a.look) && !info.swims) || info.plane || info.sun) return { x: X, y: S + Math.max(0.25, (own - S) * c.sy + 0.2) - (info.air ? 0 : 0), z: info.sun || /☁/.test(a.look) ? -3 : 0, fly: 1 }; if (INSIDE.test(a.look) || info.swims || y > 4.4 || !(info.floats || a.people || info.vehicle)) return { x: X, y: clamp(own * 0.9 - a.h / 2, 0.02, S - a.h - 0.06), z: 0.3, fly: 1 }; return { x: X, y: S - (info.floats ? a.h * 0.07 : 0.03), z: 0, float: 1 }; }
    if (c.mode === "plain") { if (c.one || y >= 4.4) return { x: X, y: 0, z: a.info.back ? -0.6 : 0 }; return { x: X, y: Math.max(0, mid(y) * c.sy - a.h / 2), z: 0, fly: 1 }; }
    if (a.people || info.legs || info.vehicle || info.building || info.back || info.sways) if (y >= 1.2 && !info.air && !info.plane) { let front = null; if (a.people && c.mode !== "counter" && y < 4.4) for (const b of Object.values(this.on)) if (b !== a && !b.fly && b.h > a.h * 0.7 && Math.abs(b.x - X) < (b.w + a.w) / 2 * 0.9) front = Math.max(front ?? -9, b.z + b.d / 2 + 0.35); return { x: X, y: c.mode === "counter" && a.people && a.h < 1.5 ? 0.42 : 0, z: c.mode === "counter" ? -1.15 : (y >= 4.4 ? (y - 5) * 0.8 : front ?? -(4.6 - y) * 1.1) - (info.back ? info.back + 0.6 : 0) }; }
    if (y >= 4.4 || this.alone.has(a.spec) && at === a.spec.at) return { x: X, y: c.top, z: c.mode === "counter" ? 0.12 : (Math.max(y, 4.4) - 5) * 0.8 - (info.back ? info.back : 0) + (a.d < 0.7 ? 0.12 : 0) };
    const sun = info.sun || /☁|🌧|🌕|⭐|🌈|⛈/.test(a.look); let Y = up(own) + (c.mode === "counter" ? c.top * 0.55 : 0);
    for (const b of Object.values(this.on)) if (b !== a && b.name !== a.name && Math.abs(b.x - X) < (b.w + a.w) / 2 * 0.8 && !b.fly) { const s = b.info.seat, top = b.y + (s && !s.in ? s.y * b.m.k * b.k : b.h); if (s && !s.in && Math.abs(top - Y) < 0.55) return { x: X, y: top, z: b.z, seat: b }; if (Y < b.y + b.h && Y + a.h > b.y + b.h * 0.8) Y = Math.max(Y, b.y + b.h + 0.08); }
    return { x: X, y: Math.max(c.top + 0.05, Y), z: sun ? (c.set.room ? -2.5 : -2.2) : c.mode === "counter" ? -0.1 : 0, fly: 1 };
  }
  floor() { return this.sc.mode === "counter" ? this.sc.top : 0; }
  get(n) { return this.on[String(n)] || null; }
  // ---------------------------------------------------------------- things come and go
  add(name, spec, look, m, t) { const a = new Actor(name, look, spec, m, this); a.born = t; a.scene = this.sets.length - 1; this.actors.push(a); this.root.add(a.node); a.mv.a = {}; return a; }
  put(name, spec, d, shots) {
    const look = AS[String(spec.is).toLowerCase()] || spec.is, a = this.add(name, spec, look, this.sc.models.get(spec) || this.model(spec, this.sc.mode), d), at = spec.at || [5, 3];
    if (spec.level != null) a.mv.now.lv = clamp(spec.level > 1 ? spec.level / 100 : spec.level); a.people = a.m.person ? a.m.all || [a.m] : null;
    const p = this.spot(at, a); if (a.pivot) { a.face.scale.x = this.sc.sx; a.w *= this.sc.sx; } else if (isAt(at) && !p.seat) this.room(a, p); a.fly = !!p.fly; a.float = p.float; Object.assign(a.mv.now, { x: p.x, y: p.y, z: p.z }); a.placed = 1; this.sit(a, p, d, true);
    const way = this.way(name, shots) ?? (a.x > 0.8 && !a.info.vehicle && !a.info.plane ? -1 : 1); a.way = way; a.rest = a.people ? clamp(-a.x * 0.16, -0.5, 0.5) : a.sided ? (way < 0 ? Math.PI - 0.16 : -0.16) : a.info.upright || a.m.info.card ? clamp(-a.x * 0.035, -0.18, 0.18) : clamp(-a.x * 0.05, -0.25, 0.25) - (a.w > 1.1 && !a.info.hollow && !a.info.wide ? 0.22 : 0.05);
    if (a.info.flat || a.info.steps || a.info.wide && !a.sided) a.rest *= 0.3; if (this.sc.mode === "map" && !a.sided) a.rest = 0; a.mv.now.ry = a.rest;
    if (spec.from) { const far = 7 * Math.max(1, this.sc.sx), q = { left: [-far, 0], right: [far, 0], top: [0, 5], bottom: [0, -3] }[spec.from], to = { x: a.x, y: a.y, z: a.z }; Object.assign(a.mv.now, { x: a.x + q[0], y: a.y + q[1], v: 1 }); a.show0 = d; this.walk(a, d, 1.0, to, "o"); }
    else a.mv.to(d, 0.45, "b", { v: 1 });
    this.on[name] = a; if (spec.name) this.tag(a, spec.name, d + 0.35); return a;
  }
  /** Which way will it set out? */
  way(name, shots) { const a = shots.do ? [shots] : shots; for (const s of a) for (const o of s.do || []) if ((o.who === name || (o.what === name && /push|carry/.test(o.does))) && isAt(o.to)) { const x = isAt((shots.do ? shots : s).put?.[name]?.at) ? (shots.do ? shots : s).put[name].at[0] : (this.known[name]?.at?.[0] ?? 5); if (Math.abs(o.to[0] - x) > 0.4) return o.to[0] > x ? 1 : -1; } return null; }
  /** Nothing stands inside something else by accident. */
  room(a, p) {
    for (let k = 0; k < 6; k++) { let hit = null; for (const b of Object.values(this.on)) { if (b.info.hollow || INSIDE.test(b.look) || a.info.hollow || INSIDE.test(a.look)) continue; const same = Math.abs(p.z - b.z) < (a.d + b.d) / 2 * 0.8 && p.y < b.y + b.h * 0.92 && p.y + a.h * 0.92 > b.y; if (same && Math.abs(p.x - b.x) < (a.w + b.w) / 2 * 0.86) { hit = b; break; } }
      if (!hit) return; const dx = p.x - hit.x, need = (a.w + hit.w) / 2 * 0.9; if (Math.abs(dx) < 0.45 || need - Math.abs(dx) > 1.1) { p.z = hit.z + (hit.d + a.d) / 2 + 0.05; if (hit.fly && !p.fly) p.y = p.y; } else p.x = hit.x + Math.sign(dx) * need; }
  }
  /** It takes its place in or on something: small enough to fit, beside what is there already. */
  sit(a, p, t, now) {
    for (const b of Object.values(this.on)) b.riders = b.riders.filter((r) => r !== a); a.seat = null; const b = p.seat; if (!b || b === a) { if (a.sat) { a.mv.to(t, 0.4, "", { sit: 0 }); a.sat = 0; } return p; }
    const s = b.info.seat, k = b.m.k * b.k, x0 = b.x; if (s?.w && p.in) { const w = s.w * k, dd = s.d * k, all = a.m.all; if (all) { const n = all.length, one = all[0], per = Math.max(1, Math.ceil(n * 0.6)), z = Math.min(1.3, w / per / (one.w * 1.04), dd / one.d); all.forEach((q, i) => { const r = i < per ? 0 : 1, m = r ? n - per : per, c = r ? i - per : i; q.obj.scale.setScalar(z); q.home = [(c - (m - 1) / 2) * one.w * z * 1.03, r * one.h * z, 0]; q.obj.position.set(...q.home); }); a.w = per * one.w * z; a.h = one.h * z * (n > per ? 2 : 1); a.d = one.d * z; a.tilt.position.y = a.h / 2; a.face.position.y = -a.h / 2; } else { const z = Math.min(1, w / a.w, dd / a.d); this.size(a, a.k * z, t, now ? 0 : 0.5); } p.x += (s.x || 0) * k * (b.way || 1); }
    else if (p.in && INSIDE.test(b.look)) { const z = Math.min(1, b.w * 0.8 / a.w, b.h * 0.72 / a.h); if (z < 1) { this.size(a, a.k * z, t, now ? 0 : 0.5); p.y = b.cy - a.h / 2; } }
    const mates = b.riders.filter((r) => r !== a); if (mates.length && !a.people) { const right = Math.max(...mates.map((r) => r.x + r.w / 2)), left = Math.min(...mates.map((r) => r.x - r.w / 2)); if (right + a.w <= b.x + b.w * 0.52) p.x = right + a.w / 2 + 0.04; else if (left - a.w >= b.x - b.w * 0.52) p.x = left - a.w / 2 - 0.04; else p.y = Math.max(...mates.map((r) => r.y + r.h)); }
    if (a.people && (p.sit || (s && !s.in && /🚲|🛵|🏍|🐎|🐴|🐪|🐫|🪑|🛏/u.test(b.look)))) { p.y = b.y + (p.sit ? 0.12 : s.y * k - 0.5 * a.people[0].scale); a.sat = 1; if (now) a.mv.now.sit = 1; else a.mv.to(t, 0.4, "", { sit: 1 }); }
    if (now) Object.assign(a.mv.now, { x: p.x, y: p.y, z: p.z }); b.riders.push(a); a.seat = b; return p;
  }
  size(a, k, t, dur, ease = "b") { const f = k / a.k, h = a.h; a.w *= f; a.h *= f; a.d *= f; a.k = k; if (dur) a.mv.to(t, dur, ease, { s: k }); else a.mv.now.s = k; if (a.fly && !a.seat) a.mv.to(t, Math.max(dur, 0.01), "", { y: Math.max(0, a.y - (a.h - h) / 2) }); }
  again(n, d) { n = String(n); const spec = this.known[n]; if (!spec || this.on[n] || Object.keys(this.on).some((k) => k.startsWith(n))) return; const at = isAt(spec.at) || this.on[spec.at?.[1]] ? spec.at : [5, 3]; this.put(n, { ...spec, at }, d, []); }
  clear(t) { for (const a of new Set(Object.values(this.on))) a.gone = Math.min(a.gone, t); this.actors.forEach((a) => (a.gone = Math.min(a.gone, t))); this.fx.forEach((e) => (e.t1 = Math.min(e.t1, t))); this.tags.forEach((g) => (g.t1 = Math.min(g.t1, t))); this.on = {}; this.lines = []; }
  tag(a, text, t) { a.tag && (a.tag.t1 = t); a.tag = { a, text, t0: t, t1: 1e9 }; this.tags.push(a.tag); }
  effect(e, t0, t1) { e.t0 = t0; e.t1 = t1 ?? t0 + e.len; e.scene = this.sets.length - 1; e.obj.visible = false; this.root.add(e.obj); this.fx.push(e); return e; }
  burst(kind, a, t, c, size) { const e = fx[kind](c, size ?? clamp(Math.max(a.w, a.h) * 0.75, 0.5, 1.5), this.fx.length + 1), p = V(a.x, a.cy, a.z + a.d / 2); e.obj.position.copy(p); return this.effect(e, t); }

  // ---------------------------------------------------------------- one shot
  play(s, d, later) {
    this.shot = s;
    const put = Object.entries(s.put || {}), next = [s]; for (const l of later) { if (l.place || l.zoom) break; next.push(l); }
    for (const [n, spec] of put) { if (this.on[n]) { this.go(this.on[n], { to: spec.at || [5, 3] }, d); continue; } this.known[n] = spec; this.put(n, spec, d, next); d += 0.22; }
    d += put.length ? 0.45 : 0.1; let last = 0;
    for (let o of s.do || []) {
      const to = o.to; if (!o.what) o = { ...o, what: typeof to === "string" ? to : typeof to?.[0] === "string" ? to[1] : undefined }; if (/^(go|carry)$/.test(o.does) && !to) o = { ...o, to: o.what ? ["by", o.what] : null };
      this.again(o.who, d); if (o.what) this.again(o.what, d); const a = this.get(o.who), fn = { shake: "quiver", name: "called", show: "point" }[o.does] || o.does, at = o.with && last ? last : d;
      if (!a || !this[fn] || (o.what && !this.get(o.what))) { console.warn("film: cannot", JSON.stringify(o)); continue; }
      const took = this[fn](a, o, at) ?? 0.5; last = at; d = Math.max(d, at + took + 0.12);
    }
    return d;
  }
  look(a, b) { return Math.atan2(b.x - a.x, Math.max(0.35, (b.z - a.z) * 0.5 + 0.5)); }
  /** It goes there on its own feet, wheels or wings, and takes along what it carries. */
  walk(a, t, dur, p, ease = "s", keep = false) {
    const dx = p.x - a.x, dz = p.z - a.z, L = Math.hypot(dx, dz), way = Math.sign(dx) || 1;
    if (L > 0.12) {
      if (a.people) { const v = L / dur, ry = Math.atan2(dx, Math.max(dz, Math.abs(dx) * 0.18)); a.mv.to(t, 0.18, "s", { ry }).to(t, 0.15, "l", { gait: 1, run: clamp((v - 2.4) / 2.5) }).to(t + dur - 0.2, 0.25, "l", { gait: 0, run: 0 }); if (!keep) a.mv.to(t + dur, 0.3, "s", { ry: ry * 0.35 }); a.rest = ry * 0.35; }
      else if (a.sided) { const ry = dx < -0.05 ? Math.PI - 0.16 : -0.16; if (Math.abs(ry - a.mv.now.ry) > 0.1) a.mv.to(t, 0.3, "s", { ry }); a.way = way; a.mv.to(t, 0.15, "l", { gait: 1 }).to(t + dur - 0.2, 0.25, "l", { gait: 0 }); a.rest = ry; }
      a.mv.to(t, dur, ease, { dist: (a.mv.now.dist || 0) + L * (a.info.roll ? way : 1) });
    }
    this.shift(a, t, dur, p.x - a.x, p.y - a.y, p.z - a.z, ease);
  }
  shift(a, t, dur, dx, dy, dz, ease) { for (const r of a.riders) this.shift(r, t, dur, dx, dy, dz, ease); const v = {}; if (dx) v.x = a.x + dx; if (dy) v.y = a.y + dy; if (dz) v.z = a.z + dz; a.mv.to(t, dur, ease, v); }
  time(a, L) { return a.people ? clamp(0.5 + L / 2.6, 0.7, 2.4) : a.info.legs ? clamp(0.5 + L / 3, 0.7, 2.2) : clamp(0.5 + L / 4.2, 0.6, 1.9); }
  go(a, o, t) {
    const p = this.spot(o.to, a), L = Math.hypot(p.x - a.x, p.y - a.y, p.z - a.z), dur = this.time(a, L), was = a.y; if (p.seat === a.seat) p.seat = null; this.sit(a, p, t + dur * 0.6, false); const fly = !!p.fly;
    if (Math.abs(p.y - was) > 0.3 && !a.fly && !fly && p.seat) { const top = Math.max(p.y, was) + 0.35, dy = p.y - was; this.walk(a, t, dur, { ...p, y: was }); a.mv.to(t + dur * 0.55, dur * 0.25, "o", { y: top }).to(t + dur * 0.8, dur * 0.2, "i", { y: p.y }); void dy; }
    else this.walk(a, t, dur, p); a.fly = fly && !p.seat; return dur;
  }
  jump(a, o, t) { const p = o.to ? this.spot(o.to, a) : { x: a.x, y: a.y, z: a.z }, top = Math.max(a.y, p.y) + (o.level == null ? 0.95 : 0.3 + 1.9 * o.level); a.mv.to(t, 0.9, "l", { x: p.x, z: p.z }).to(t, 0.45, "o", { y: top }).to(t + 0.45, 0.45, "i", { y: p.y }); a.ev.push({ k: "up", t0: t, t1: t + 0.8 }); if (o.to) this.sit(a, p, t + 0.8, false); return 0.95; }
  fall(a, o, t) { let p; if (o.to) p = this.spot(o.to, a); else { let y = this.sc.mode === "counter" ? this.sc.top : this.sc.mode === "sea" ? 0.02 : 0; for (const b of Object.values(this.on)) if (b !== a && b.info.seat && !b.info.seat.in && !b.info.building && Math.abs(b.x - a.x) < b.w / 2 && b.y + b.h <= a.y + 0.05) y = Math.max(y, b.y + b.info.seat.y * b.m.k * b.k); p = { x: a.x, y, z: a.z }; } this.shift(a, t, 0.9, p.x - a.x, p.y - a.y, p.z - a.z, "g"); a.fly = false; if (this.sc.mode !== "air") { const e = this.burst("puff", a, t + 0.64, "#d8cfc0", 0.4); e.obj.position.set(p.x, p.y + 0.08, p.z + 0.2); } return 0.95; }
  push(a, o, t) {
    const b = this.get(o.what), p = this.spot(o.to || [8, 5], b), way = p.x >= b.x ? 1 : -1; b.way = way; if (b.sided) b.mv.to(t, 0.01, "l", { ry: way < 0 ? Math.PI - 0.1 : -0.1 });
    const mate = b.ev.find((e) => e.k === "pushed" && Math.abs(e.t0 - t) < 1.5); if (mate) return this.helps(a, b, mate, t);
    const s = a.people?.[0].scale || 1, gap = (b.info.grip ? -b.info.grip[0] * b.m.k * b.k : b.w / 2) + (a.people ? 0.47 * s : a.w / 2), near = b.x - way * gap; let first = 0;
    if (Math.abs(near - a.x) > 0.12) { first = this.time(a, Math.abs(near - a.x)) * 0.85; this.walk(a, t, first, { x: near, y: a.y, z: b.z }, "s", true); } else a.mv.to(t, 0.2, "s", { ry: way * 1.42, z: b.z });
    b.ev.push({ k: "pushed", t0: t, first, way, near, by: a, x: p.x }); const L = Math.abs(p.x - b.x), dur = clamp(0.8 + L / 1.9, 1, 3.2), team = (this.shot.do || []).filter((q) => q.does === "push" && q.what === o.what).length > 1, heavy = b.riders.some((r) => (r.spec.n || 1) > 1) ? (team ? 1.05 : 1.7) : 1; a.ev.push({ k: "push", t0: t + first - 0.2, t1: t + first + dur * heavy + 0.15, b, way, hard: heavy > 1 ? 1 : 0.55 });
    this.walk(b, t + first, dur * heavy, { x: p.x, y: b.y, z: b.z }, "s"); this.walk(a, t + first, dur * heavy, { x: p.x - way * gap, y: a.y, z: b.z }, "s", true); a.mv.to(t + first + dur * heavy + 0.15, 0.4, "s", { ry: way * 0.7 }); return first + dur * heavy;
  }
  /** A second one pushes the same thing at the same time. */
  helps(a, b, m, t) {
    const push = m.by.ev.find((e) => e.k === "push" && e.b === b && e.t0 >= m.t0 - 0.3), end = push.t1 - 0.15, start = m.t0 + m.first, x0 = m.near - m.way * 0.1, z = b.z - 0.42; m.by.mv.a.z = [[0, m.by.z + 0.2]]; this.walk(a, t, Math.max(0.5, start - t), { x: x0, y: a.y, z }, "s", true);
    a.ev.push({ ...push, side: -1 }); this.walk(a, start, end - start, { x: x0 + (m.by.x - m.near), y: a.y, z }, "s", true); return end - t;
  }
  carry(a, o, t) {
    const b = this.get(o.what); let first = 0; if (Math.hypot(a.x - b.x, a.z - b.z) > (a.w + b.w) / 2 + 0.35) { const n = this.spot(["by", o.what], a); first = this.time(a, Math.hypot(n.x - a.x, n.z - a.z)); this.walk(a, t, first, n, "s", true); }
    const p = this.spot(o.to || [8, 5], a), dir = Math.sign(p.x - a.x) || 1; if (!a.people) { const dur = this.time(a, Math.abs(p.x - a.x)), q = { x: p.x + (b.x - a.x), y: b.y, z: b.z }; this.walk(a, t + first, dur, p); this.shift(b, t + first, dur, q.x - b.x, 0, 0, "s"); return first + dur; }
    const s = a.people[0].scale, big = b.w > 1.1 ? Math.max(0.45, 1.1 / b.w) : 1; if (big < 1) this.size(b, b.k * big, t + first, 0.35); b.mv.to(t + first, 0.4, "s", { x: a.x + dir * (0.32 * s + b.w / 2), y: a.y + 0.82 * s, z: a.z + 0.05 }); b.fly = true; a.mv.to(t + first, 0.2, "s", { ry: dir * 1.3 }); const dur = this.time(a, Math.hypot(p.x - a.x, p.z - a.z)); a.ev.push({ k: "hold", t0: t + first, t1: 1e9, b });
    if (!a.riders.includes(b)) a.riders.push(b); this.walk(a, t + first + 0.45, dur, p, "s", true); return first + 0.45 + dur;
  }
  give(a, o, t) {
    const b = this.get(o.what), n = clamp(o.n || 1, 1, 8), way = Math.sign(b.x - a.x) || 1; if (a.people) { a.mv.to(t, 0.2, "s", { ry: this.look(a, b) }).to(t + 0.9 + n * 0.28, 0.4, "s", { ry: a.rest }); a.ev.push({ k: "reach", t0: t, t1: t + 0.55 + n * 0.28, b }); } if (b.people) { b.mv.to(t, 0.3, "s", { ry: this.look(b, a) }); b.ev.push({ k: "reach", t0: t + 0.5, t1: t + 0.95 + n * 0.28, b: a }); }
    const look = AS[o.is] || o.is || "dot"; for (let i = 0; i < n; i++) {
      const m = make(look, { c: o.color, size: DRAWN.has(String(look).split(":")[0]) ? null : "small" }), c = this.add("_" + this.actors.length, { is: look }, look, m, t + i * 0.28), u = t + i * 0.28, z = Math.min(1, 0.75 / Math.max(m.w, m.h)); c.k = z; c.mv.now.s = z; c.h *= z; c.w *= z; c.fly = 1;
      const from = this.hand(a, way), to = b.people ? this.hand(b, -way) : { x: b.x + ((i % 3) - 1) * Math.min(0.25, b.w / 5) - way * b.w * 0.2, y: b.cy, z: b.z + b.d * 0.3 }; Object.assign(c.mv.now, { x: from.x, y: from.y - c.h / 2, z: from.z + 0.1, ry: -0.2 }); const top = Math.max(from.y, to.y) + 0.35 + 0.12 * (i % 3);
      c.mv.to(u, 0.12, "l", { v: 1 }).to(u + 0.05, 0.8, "s", { x: to.x, z: to.z + 0.1 }).to(u + 0.05, 0.4, "o", { y: top - c.h / 2 }).to(u + 0.45, 0.4, "i", { y: to.y - c.h / 2 }).to(u + 0.88, 0.2, "l", { v: 0 }); c.gone = u + 1.1; c.passing = 1;
    }
    b.mv.to(t + 0.88, 0.1, "o", { bump: 1 }).to(t + 0.98 + (n - 1) * 0.28, 0.35, "o", { bump: 0 }); return 1 + (n - 1) * 0.28;
  }
  hand(a, way) { return a.people ? { x: a.x + way * 0.36 * a.people[0].scale, y: a.y + 1.05 * a.people[0].scale, z: a.z + 0.2 } : { x: a.x + way * a.w * 0.4, y: a.cy, z: a.z + a.d * 0.3 }; }
  /** Where a line between the two leaves the one and reaches the other, asked again every moment. */
  ends(a, b, gap = 0.06) {
    const p = V(), q = V(), dir = V(), box = (n, s) => { const k = n.node.scale.x || 0.001; return Math.min((n.w * k / n.k) / 2 / Math.max(Math.abs(dir.x), 0.01), (n.h * k / n.k) / 2 / Math.max(Math.abs(dir.y), 0.01), Math.max(0.2, (n.d * k / n.k) / 2) / Math.max(Math.abs(dir.z), 0.01)) * s; };
    const go = () => { const at = (n, v) => v.set(n.node.position.x, n.node.position.y + (n.h * (n.node.scale.x / n.k)) / 2, n.node.position.z); at(a, p); at(b, q); const ta = p.y + a.h / 2, tb = q.y + b.h / 2, la = p.y - a.h / 2, lb = q.y - b.h / 2, hi = Math.min(ta, tb), lo = Math.max(la, lb); if (hi - lo > 0.15 && Math.abs(q.x - p.x) > (a.w + b.w) / 2) p.y = q.y = Math.min(hi - 0.06, lo + (hi - lo) * 0.62); dir.subVectors(q, p); const L = dir.length() || 1; dir.divideScalar(L); let r = box(a, 0.94) + gap, s = box(b, 0.94) + gap; if (r + s > L - 0.35) r = s = Math.max(0, (L - 0.35) / 2); p.addScaledVector(dir, r); q.addScaledVector(dir, -s); }; return { p, q, go };
  }
  flow(a, o, t) { const b = this.get(o.what), e = this.ends(a, b), ray = a.info.sun || a.info.bulb || a.info.lights || /🔦|☀/.test(a.look), s = fx.stream((v) => { e.go(); v.copy(e.p); }, (v) => v.copy(e.q), paint(o.color, ray ? "sun" : "sun"), { ray, grown: (u) => smooth((u - t) / 0.6) }); this.effect(s, t, 1e9); this.lines.push([a, b, s]); return 1.5; }
  link(a, o, t) { const b = this.get(o.what), e = this.ends(a, b, -0.04), r = fx.rod(paint(o.color, "#cfe0e2"), 0.045); r.at = (u) => { e.go(); r.put(e.p, e.q, smooth((u - t) / 0.6)); }; this.effect(r, t, 1e9); this.lines.push([a, b, r]); return 0.6; }
  arrow(a, o, t) {
    const r = fx.arrow(paint(o.color, "sun"), clamp(0.055 * Math.max(1, this.sc.sx), 0.06, 0.1)); if (o.what && !isAt(o.to)) { const b = this.get(o.what), e = this.ends(a, b); r.at = (u) => { e.go(); e.p.z += 0.12; e.q.z += 0.12; r.put(e.p, e.q, smooth((u - t) / 0.7)); }; this.lines.push([a, b, r]); }
    else { const ghost = { w: 0.1, h: 0.1, d: 0.1, info: {}, look: "", fly: 1, x: a.x, y: 0, z: a.z }, q = this.sc.mode === "map" || this.sc.mode === "air" ? this.spot(o.to, ghost) : { x: (clamp(o.to[0], 0.2, 9.8) - 5) * UX * this.sc.sx, y: mid(o.to[1]) * (this.sc.mode === "plain" ? this.sc.sy : 1) }; const old = a.spec.at && isAt(a.spec.at) && a.spec.at[1]; if (a.fly && old && !q.fly) q.y = a.cy + (mid(o.to[1]) - mid(old)) * Math.max(1, this.sc.sy); let v = V(q.x - a.x, (o.to && Math.abs(o.to[1] - (a.atY ?? old ?? 9)) < 0.45 ? 0 : (q.y ?? 0) - a.cy), this.sc.mode === "map" ? q.z - a.z : 0); if (this.sc.mode === "map" || (Math.abs(v.x) > 0.8 && Math.abs(v.y) < 0.55 && !a.fly)) v.y = 0; const L0 = v.length() || 1, dir = v.clone().divideScalar(L0), edge = Math.min(a.w / 2 / Math.max(Math.abs(dir.x), 0.01), a.h / 2 / Math.max(Math.abs(dir.y), 0.01)) + 0.05, len = clamp(L0 - edge, 0.75, 4), p = V(), e = V(); r.at = (u) => { const k = a.node.scale.x / a.k; p.set(a.node.position.x, a.node.position.y + (a.h * k) / 2, a.node.position.z + (Math.abs(dir.x) < 0.3 || a.d < 0.6 ? 0.08 : 0)).addScaledVector(dir, edge); e.copy(p).addScaledVector(dir, len); r.put(p, e, smooth((u - t) / 0.6) * smooth((a.gone - u) / 0.25)); }; r.reach = { a, dir, len: edge + len }; this.lines.push([a, a, r]); }
    r.own = a; this.effect(r, t, 1e9); return 0.75;
  }
  stop(a, o, t) { for (const g of a.glows) g.t1 = Math.min(g.t1, t + 0.3); for (const [p, q, e] of this.lines) if (a === p || a === q) e.t1 = Math.min(e.t1, t + 0.2); return 0.4; }
  attract(a, o, t) { const b = this.get(o.what), side = Math.abs(b.x - a.x) >= Math.abs(b.cy - a.cy), mx = (a.x + b.x) / 2, my = (a.cy + b.cy) / 2, n = Math.hypot(b.x - a.x, b.cy - a.cy) || 1, gap = (side ? a.w + b.w : a.h + b.h) / 2 + 0.03; if (gap < n) for (const [q, s] of [[a, -1], [b, 1]]) this.walk(q, t + 0.1, 0.9, { x: mx + s * (b.x - a.x) / n * gap / 2, y: q.fly || !side ? Math.max(0, my + s * (b.cy - a.cy) / n * gap / 2 - q.h / 2) : q.y, z: q.z }, "i"); return 1.05; }
  repel(a, o, t) { const b = this.get(o.what), n = Math.hypot(b.x - a.x, b.cy - a.cy) || 1; for (const [q, s] of [[a, -1], [b, 1]]) this.walk(q, t + 0.1, 0.9, { x: q.x + s * (b.x - a.x) / n * 1.5, y: q.fly ? Math.max(0, q.y + s * (b.cy - a.cy) / n * 1.1) : q.y, z: q.z }, "o"); return 1; }
  hit(a, o, t) { const b = this.get(o.what), dx = b.x - a.x, dy = b.cy - a.cy, n = Math.hypot(dx, dy) || 1, r = Math.min((a.w + b.w) / 2 / Math.max(Math.abs(dx / n), 0.01), (a.h + b.h) / 2 / Math.max(Math.abs(dy / n), 0.01)), go = Math.max(0, n - r); this.walk(a, t, 0.42, { x: a.x + dx / n * go, y: a.fly || Math.abs(dy) > a.h ? Math.max(0, a.y + dy / n * go) : a.y, z: lerp(a.z, b.z, 0.8) }, "i", true); const e = this.burst("sparks", b, t + 0.4, "#ffd34d", 0.9); e.obj.position.set(a.x + dx / n * a.w * 0.5, a.cy + dy / n * a.h * 0.5, b.z + b.d / 2 + 0.1); b.mv.to(t + 0.4, 0.06, "l", { sh: 0.11 }).to(t + 0.5, 0.5, "l", { sh: 0 }); this.quake.push(t + 0.4); return 1; }
  split(a, o, t) {
    const n = clamp(o.n || 2, 2, 8), look = o.is || a.look, pie = a.info.pie && !o.is, name = Object.keys(this.on).find((k) => this.on[k] === a); a.mv.to(t, 0.05, "l", { sh: 0.06 }).to(t + 0.4, 0.05, "l", { sh: 0 }).to(t + 0.4, 0.15, "l", { v: 0 }); a.gone = t + 0.6; for (const [p, q, e] of this.lines) if (a === p || a === q) e.t1 = Math.min(e.t1, t + 0.4); this.burst("sparks", a, t + 0.42, "#ffe28a"); delete this.on[name]; const kids = [];
    for (let i = 0; i < n; i++) { const b = this.add(name + (i + 1), { ...a.spec, is: look, n: 1 }, look, pie ? this.piece(i, n, a) : make(look, { c: o.color || a.spec.color, size: o.is && DRAWN.has(String(look).split(":")[0]) ? null : "small" }), t + 0.42); if (!pie && !o.is) { const z = Math.min(1, a.w * 0.62 / b.w); b.k = z; b.mv.now.s = z; b.w *= z; b.h *= z; b.d *= z; } b.fly = a.fly; b.info = { ...b.info }; b.people = b.m.person ? [b.m] : null; b.placed = 1; kids.push(b); }
    const w = kids[0].w, step = pie ? 0 : Math.max(w * 1.25, 0.75), round = n > 4 && a.fly; kids.forEach((b, i) => { const an = ((i + 0.5) / n) * 6.2832; let x, y = a.fly ? a.cy - b.h / 2 : a.y, z = a.z; if (pie) { x = a.x + Math.cos(an) * 0.32; y = a.y + b.m.off[1] + Math.sin(an) * 0.32 + 0.2; } else if (round) { x = a.x + Math.cos(an) * step * 1.25; y = Math.max(0, y + Math.sin(an) * step * 0.95); } else { x = a.x + (i - (n - 1) / 2) * step; } Object.assign(b.mv.now, pie ? { x: a.x + b.m.off[0], y: a.y + b.m.off[1], z } : { x: a.x, y, z }); if (pie) x += b.m.off[0]; b.mv.to(t + 0.42, 0.1, "l", { v: 1 }).to(t + 0.5, 0.7, "o", { x, y, z }); b.rest = 0; this.on[name + (i + 1)] = b; }); this.on[name] = kids[0]; return 1.3;
  }
  piece(i, n, a) { const key = `slice${n}.${i}`, k = a.m.k; const { Builder } = this.kit; const b = new Builder(); slice(b, (i * 360) / n, ((i + 1) * 360) / n); const g = b.done(), box = new T.Box3().setFromObject(g), c = box.getCenter(V()), s = box.getSize(V()), h = new T.Group(); g.position.set(-c.x * k, -box.min.y * k, 0); g.scale.setScalar(k); h.add(g); void key; return { obj: h, w: s.x * k, h: s.y * k, d: s.z * k, k, info: { upright: 1 }, parts: {}, off: [c.x * k, box.min.y * k + a.h / 2] }; }
  join(a, o, t) { const b = this.get(o.what), name = String(o.what); this.walk(a, t, 0.75, { x: b.x, y: b.fly || a.fly ? b.cy - a.h / 2 : b.y, z: b.z }, "i", true); a.mv.to(t + 0.62, 0.18, "l", { v: 0 }); a.gone = t + 0.85; for (const k of Object.keys(this.on)) if (this.on[k] === a) delete this.on[k]; for (const [p, q, e] of this.lines) if (a === p || a === q) e.t1 = Math.min(e.t1, t + 0.7); if (o.is) return 0.65 + this.become(b, { ...o, who: name }, t + 0.65); if (!b.level && !INSIDE.test(b.look) && Math.max(b.w, b.h) < 2.6) this.size(b, b.k * 1.16, t + 0.65, 0.4); return 1.1; }
  become(a, o, t) {
    const name = Object.keys(this.on).find((k) => this.on[k] === a), look = AS[o.is] || o.is, spec = { is: look, color: o.color, n: o.n, size: o.size || a.spec.size, level: o.level, at: a.spec.at }, b = this.add(name, spec, look, this.model(spec, this.sc.mode), t + 0.2); a.mv.to(t, 0.28, "i", { v: 0 }); a.gone = t + 0.32; this.burst("puff", a, t + 0.08, "#dffaf5", clamp(Math.max(a.w, a.h, b.h) * 0.6, 0.5, 1.4)); b.people = b.m.person ? b.m.all || [b.m] : null;
    if (o.level != null) b.mv.now.lv = o.level; const top = a.y + a.h / 2; b.fly = a.fly || (b.info.air && a.y > 0.4); Object.assign(b.mv.now, { x: a.x, y: a.fly ? Math.max(0, top - b.h / 2) : a.y, z: a.z, ry: b.people ? clamp(-a.x * 0.16, -0.5, 0.5) : b.sided ? (a.way < 0 ? Math.PI - 0.16 : -0.16) : b.info.wide || b.info.upright ? 0 : -0.2 }); b.rest = b.mv.now.ry; b.placed = 1; b.way = a.way; b.mv.to(t + 0.2, 0.45, "b", { v: 1 }); b.riders = a.riders; b.seat = a.seat; if (a.seat) a.seat.riders = a.seat.riders.map((r) => (r === a ? b : r));
    for (const k of Object.keys(this.on)) if (this.on[k] === a) this.on[k] = b; for (const l of this.lines) if (l[0] === a || l[1] === a) l[2].t1 = Math.min(l[2].t1, t + 0.2); if (a.tag && !o.name) { a.tag.t1 = t; } if (o.name) this.tag(b, o.name, t + 0.5); return 0.9;
  }
  grow(a, o, t) { this.size(a, a.k * Math.min(1.5, Math.max(1.12, 4.2 / Math.max(a.w, a.h))), t, 0.8); return 0.9; }
  shrink(a, o, t) { this.size(a, Math.max(a.k * 0.6, 0.25), t, 0.8, ""); return 0.9; }
  halo(a, c, t, more) { const g = { t0: t, t1: 1e9, c, ...more }; a.glows.push(g); return g; }
  heat(a, o, t) { this.halo(a, "#ff5a1f", t); const e = fx.weather("heat", a.w, a.h); this.follow(e, a); this.effect(e, t, 1e9); this.lines.push([a, a, e]); a.mv.to(t + 0.4, 0.1, "l", { sh: 0.03 }).to(t + 1.4, 0.1, "l", { sh: 0 }); return 1.5; }
  cool(a, o, t) { this.halo(a, "#6cc8ff", t); const e = fx.weather("cool", a.w, a.h); this.follow(e, a); this.effect(e, t, 1e9); this.lines.push([a, a, e]); return 1.3; }
  follow(e, a) { const at = e.at; e.at = (t, k) => { e.obj.position.copy(a.node.position); e.obj.visible = a.node.visible; at(t, k); }; }
  glow(a, o, t) { this.halo(a, paint(o.color, "sun"), t); a.mv.to(t, 0.22, "o", { bump: 1 }).to(t + 0.22, 0.4, "", { bump: 0 }); return 1.2; }
  point(a, o, t) { this.halo(a, "#ffffff", t, { t1: t + 1.9, ring: 1 }); a.mv.to(t, 0.25, "o", { bump: 1.6 }).to(t + 0.25, 0.5, "", { bump: 0 }); this.lean.push([t, t + 1.9, a]); return 1.4; }
  lean = [];
  quiver(a, o, t) { a.mv.to(t, 0.08, "l", { sh: 0.07 }).to(t + 0.75, 0.2, "l", { sh: 0 }); return 0.95; }
  spin(a, o, t) { const flat = a.info.wide || a.info.flat || a.info.wheelspin || a.info.roll; a.mv.to(t, 1.6, "s", flat ? { rz: a.mv.now.rz - Math.PI * 2 } : { ry: a.mv.now.ry + Math.PI * 2 }); return 1.6; }
  turn(a, o, t) { const g = clamp(o.n ?? 90, -360, 360); const r0 = a.mv.now.rz; a.mv.to(t, 0.8, "", { rz: r0 - g * RAD }); if (/^plank/.test(a.look)) { const m = a.y + a.h / 2; for (const r of a.riders) { const dx = r.lx ?? (r.lx = r.x - a.x), up = a.h / 2; for (let i = 1; i <= 4; i++) { const u = r0 - (g * RAD * i) / 4; r.mv.to(t + (i - 1) * 0.2, 0.2, "l", { x: a.x + dx * Math.cos(u) - up * Math.sin(u), y: m + dx * Math.sin(u) + up * Math.cos(u), rz: u }); } } } if (!a.fly && !a.pivot && Math.abs(g % 180) > 45 && a.h > a.w * 1.3 && !a.seat) a.mv.to(t, 0.8, "", { y: a.y - (a.h - a.w) / 2 }); return 0.85; }
  fill(a, o, t) { const l = clamp((o.level ?? 1) > 1 ? o.level / 100 : o.level ?? 1, 0.02, 1); a.mv.to(t, 1.2, "", { lv: l }); return 1.3; }
  leave(a, o, t) { let d = 0; if (o.to) { d = this.go(a, o, t); } else if (a.people || a.info.vehicle) { d = 0; } a.mv.to(t + d, 0.35, "i", { v: 0 }); a.gone = t + d + 0.4; if (!o.to) this.burst("puff", a, t + 0.12, "#dfeeee", clamp(Math.max(a.w, a.h) * 0.5, 0.35, 1.1)); for (const [p, q, e] of this.lines) if (a === p || a === q) e.t1 = Math.min(e.t1, t + d + 0.2); for (const k of Object.keys(this.on)) if (this.on[k] === a) delete this.on[k]; a.seat && (a.seat.riders = a.seat.riders.filter((r) => r !== a)); a.riders.forEach((r) => this.leave(r, {}, t + d)); return d + 0.5; }
  called(a, o, t) { this.tag(a, o.is || o.name, t); return 0.5; }

  // ---------------------------------------------------------------- what the camera has to see
  frame(i, t0, t1, fresh) {
    const box = new T.Box3(), v = V(); for (const a of this.actors) { if (a.gone < t0 + 0.5 || a.born > t1) continue; const ts = [Math.max(t0, a.born) + 0.6]; for (const p of ["x", "y", "z", "s"]) for (const k of a.mv.a[p] || []) if (k[0] >= t0 && k[0] <= Math.min(t1, a.gone)) ts.push(k[0]); if (a.spec.from) ts.shift(), ts.push(t1); for (const t of ts) { if (a.spec.from && t < a.born + 0.95) continue; const s = (a.mv.at("s", t) || 1) / a.k, x = a.mv.at("x", t), y = a.mv.at("y", t), z = a.mv.at("z", t), big = a.info.building || a.info.sun ? 0.86 : 1; box.expandByPoint(v.set(x - a.w * s * big / 2, y, z)); box.expandByPoint(v.set(x + a.w * s * big / 2, y + a.h * s * big, z + (a.m.all ? 0 : 0))); } }
    for (const e of this.fx) if (e.reach && e.t0 <= t1 && e.t1 > t0) { const { a, dir, len } = e.reach; box.expandByPoint(v.set(a.x + dir.x * len, a.cy + dir.y * len, a.z)); }
    if (box.isEmpty()) box.set(V(-2, 0, 0), V(2, 2, 0)); this.frames.push({ t: fresh ? this.sets[this.sets.length - 1].t0 : t0, box, cut: fresh, set: this.sets[this.sets.length - 1], mode: this.sc.mode, t1 });
  }

  // ---------------------------------------------------------------- any moment
  update(t) {
    for (const s of this.sets) { const on = t >= s.t0 && t < s.t1; s.obj.visible = on; if (on) { this.set = s; s.tick?.(t); } }
    fx.breathe(t); const wave = this.set?.obj.userData.wave;
    for (const a of this.actors) {
      const on = t >= a.born && t < a.gone; a.node.visible = on; if (!on) continue; const m = a.mv, g = (p) => m.at(p, t), sh = g("sh"), v = g("v"), s = g("s") * (1 + g("bump") * 0.09); let x = g("x"), y = g("y"); const z = g("z");
      if (sh) x += Math.sin(t * 57) * sh; if (a.float) y += wave ? wave(x, z, t) : 0; else if (a.fly && !a.seat && !a.passing) y += Math.sin(t * 1.5 + a.seed) * 0.03; if (a.seat?.float) y += wave ? wave(a.seat.node.position.x, a.seat.node.position.z, t) : 0;
      a.node.position.set(x, y, z); a.node.scale.setScalar(Math.max(0.0001, s * v)); a.node.visible = v > 0.01; a.tilt.rotation.z = g("rz") + (a.float ? Math.sin(t * 1.1 + a.seed) * 0.03 : 0); a.face.rotation.y = g("ry");
    }
    for (const a of this.actors) if (a.node.visible) { this.live(a, t); for (const w of a.glows) this.shine(a, w, t); }
    for (const e of this.fx) { const on = t >= e.t0 && t < e.t1; e.obj.visible = on; if (on) e.at(t, (t - e.t0) / (e.t1 - e.t0)); }
  }
  shine(a, w, t) {
    const on = t >= w.t0 && t < w.t1; if (!w.rim) { if (!on) return; w.rim = fx.outline(a.face, w.c); w.back = fx.glowBack(w.c, 1); w.ring = fx.floorRing(w.c); a.node.add(w.back); a.node.add(w.ring); w.solid = a.info.card; }
    w.rim.show(on); w.back.visible = on; w.ring.visible = on && !a.fly && !a.seat && !a.pivot; if (!on) return; const k = smooth((t - w.t0) / 0.5) * smooth((w.t1 - t) / 0.3), h = a.h / a.k, wd = a.w / a.k, big = Math.max(h, wd); w.back.position.set(0, h / 2, -(a.d / a.k) / 2 - 0.12); w.back.scale.set((wd + big * 0.75) * 1.25, (h + big * 0.75) * 1.25, 1); w.back.material.opacity = k * (0.62 + 0.12 * Math.sin(t * 4)); const r = Math.max(wd, 0.4) * 0.62 * (w.ring && w.ring1 ? 1 : 1) + 0.12; w.ring.position.y = 0.02 / (a.k || 1); w.ring.scale.setScalar(r * (1 + 0.06 * Math.sin(t * 4)) * (0.6 + 0.4 * k)); w.ring.material.opacity = 0.85 * k;
    if (a.info.bulb && !a.bulb) { a.bulb = new T.Mesh(new T.SphereGeometry(0.22, 18, 14), new T.MeshBasicMaterial({ color: "#fff3b0", toneMapped: false })); a.bulb.position.set(0, h * 0.62, 0); a.node.add(a.bulb); } if (a.bulb) { a.bulb.visible = on; a.bulb.scale.setScalar(k * Math.min(1, h)); }
  }
  /** Legs walk, wheels roll, wings beat, water stands at its level. */
  live(a, t) {
    const g = (p) => a.mv.at(p, t), P = a.m.parts || {}, dist = g("dist"), gait = g("gait"), i = a.info;
    if (a.people) { a.people.forEach((p, n) => p.pose({ clock: t, seed: a.seed + n * 2.3, dist: dist + n * 0.4, gait, run: g("run"), sit: g("sit"), ...this.doing(a, p, t) })); return; }
    const all = a.m.all || [a.m];
    all.forEach((m, n) => {
      const P = m.parts || {}, s = a.seed + n; if (m.level || i.level) { const l = P.level; if (l) l.scale.y = Math.max(0.001, g("lv") * i.level); }
      if (i.legs) for (let k = 0; k < 4; k++) if (P["leg" + k]) P["leg" + k].rotation.z = Math.sin((dist / Math.max(0.35, a.h)) * 5.2 + (k === 0 || k === 3 ? 0 : Math.PI)) * 0.5 * gait; if (P.tail) (i.swims ? (P.tail.rotation.y = Math.sin(t * (5 + gait * 6) + s) * 0.45) : (P.tail.rotation.y = Math.sin(t * 3 + s) * 0.3)); if (P.head && i.legs) P.head.rotation.z = Math.sin(t * 1.1 + s) * 0.05 - gait * 0.05;
      if (i.vehicle) for (const k in P) if (/^wheel/.test(k)) P[k].rotation.z = -dist / Math.max(0.08, P[k].position.y * m.k); if (i.roll && !a.fly) m.obj.children[0].rotation.z = 0, (a.rolls ||= 1), (a.face.children[0].rotation.z = 0), this.roll(a, m, -dist / (m.h / 2));
      if (P.wing0) { const f = i.fast ? Math.sin(t * 60 + s) * 0.5 : a.fly || gait > 0.02 || a.y > 0.3 ? Math.sin(t * 9 + s) * 0.75 : 0; for (const k of [0, 1]) P["wing" + k].rotation.x = (k ? -1 : 1) * (i.fast ? 0.3 + f : f ? 0.15 + f : 1.15) * 1; }
      for (let k = 0; k < 4; k++) if (P["flame" + k]) P["flame" + k].scale.set(1 + Math.sin(t * 11 + k * 2 + s) * 0.07, 1 + Math.sin(t * 8.5 + k * 1.7 + s) * 0.13, 1); if (P.rain) P.rain.position.y = -((t * 0.9) % 0.25);
      if (i.beats) { const b = (t * 1.25 + s) % 1; m.obj.children[0].scale.setScalar(1 + 0.07 * Math.exp(-((b - 0.12) ** 2) / 0.004) + 0.045 * Math.exp(-((b - 0.34) ** 2) / 0.005)); } if (i.breathes) m.obj.children[0].scale.set(1 + 0.05 * Math.sin(t * 1.8), 1 + 0.03 * Math.sin(t * 1.8), 1 + 0.06 * Math.sin(t * 1.8));
      if (i.spin) m.obj.children[0].rotation.y = t * i.spin; if (i.sways) m.obj.children[0].rotation.z = Math.sin(t * 1.2 + s) * 0.02; if (i.clock) { P.minute.rotation.z = -t * 1.2; P.hour.rotation.z = -t * 0.1; } if (i.compass) P.needle.rotation.z = Math.sin(t * 2) * 0.12 * Math.exp(-((t - a.born) % 6) * 0.5); if (i.rings && g("sh")) m.obj.children[0].rotation.z = Math.sin(t * 22) * 0.2;
      if (i.wheelspin) { const r = t * 0.35; P.rotor.rotation.z = r; for (let k = 0; k < 8; k++) if (P["cabin" + k]) P["cabin" + k].position.set(Math.cos(k * 0.7854 + r) * 1.4, 1.75 + Math.sin(k * 0.7854 + r) * 1.4, 0); }
      if (i.tiny && a.m.all) { const h = m.home; m.obj.position.set(h[0] + Math.sin(t * 2.1 + s * 2.4) * 0.05, h[1] + Math.cos(t * 1.7 + s * 1.9) * 0.05, h[2] + Math.sin(t * 1.9 + s) * 0.04); } m.tick?.(t);
    });
  }
  roll(a, m, r) { const c = m.obj.children[0], k = m.h / 2; if (!m.mid) { m.mid = new T.Group(); m.mid.position.y = k; while (c.children.length) { const q = c.children[0]; q.position.y -= k; m.mid.add(q); } c.add(m.mid); } m.mid.rotation.z = r; }
  /** What the arms are doing now. */
  doing(a, p, t) {
    const q = {}; for (const e of a.ev) { if (t < e.t0 || t > e.t1) continue; const w = smooth((t - e.t0) / 0.22) * smooth((e.t1 - t) / 0.22), s = p.scale * (p.obj.scale.x || 1);
      if (e.k === "up") { q.up = w; q.bend = Math.max(0, 0.4 * Math.sin((t - e.t0) * 9)) * (t - e.t0 < 0.2 ? 1 : 0); continue; }
      if (!e.b?.node) continue; const b = e.b, A = a.node.position, B = b.node.position, ry = a.face.rotation.y, side = Math.sign(B.x - A.x) || 1; let X, Y, Z = B.z, gapz = 0.17;
      if (e.k === "push") { const gr = b.info.grip; X = gr ? B.x + gr[0] * b.m.k * b.k * e.way : B.x - e.way * (b.w / 2 + 0.03); Y = gr ? B.y + gr[1] * b.m.k * b.k : B.y + Math.min(b.h * 0.72, 1.12 * s); if (gr) gapz = gr[2]; q.lean = 0.3 * w * e.hard; q.nod = -0.1 * w; }
      else if (e.k === "hold") { X = B.x - side * b.w * 0.3; Y = B.y + Math.min(0.12, b.h * 0.3); gapz = Math.min(0.24, b.d / 2 + 0.03); }
      else { X = A.x + side * 0.5 * s; Y = A.y + 1.08 * s; Z = A.z + 0.12; gapz = 0.1; }
      const loc = (k) => { const dx = X - A.x, dz = Z + k * gapz - A.z, c = Math.cos(ry), n = Math.sin(ry); return V((dx * c - dz * n) / s, (Y - A.y) / s, (dx * n + dz * c) / s); }, one = loc(1), two = loc(-1), swap = one.x > two.x; if (e.k !== "reach") { q.handL = [w, swap ? one : two]; q.handR = [w, swap ? two : one]; } else q[side > 0 ? "handL" : "handR"] = [w, one]; }
    return q;
  }
}
import * as kit from "./kit.js";
Film.prototype.kit = kit;
