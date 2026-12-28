/**
 * Plays an animation the server made (backend/app/services/animation/stage.py says what a program is).
 * The app has the same player in mobile/lib/widgets/animation.dart: what changes here changes there.
 */
export type Key = [time: number, value: number, ease?: string];
export interface Item {
  k: "c" | "r" | "p" | "t" | "flow" | "wave" | "gas";
  x: number; y: number; r?: number; w?: number; h?: number; q?: number; f?: string | null; c?: string | null; sw?: number; g?: number; o?: number;
  pts?: [number, number][]; dash?: number; close?: number; cap?: number;
  t?: string; z?: number; b?: number; mw?: number; ml?: number; al?: number; flip?: boolean;
  n?: number; sp?: number; A?: number; L?: number; m?: number;
  a?: Record<string, Key[]>; l?: Record<string, [much: number, seconds: number, start: number]>;
}
export interface Program { v: number; w: number; h: number; d: number; steps: { t: number; say: string }[]; items: Item[] }

const COLOURS: Record<string, string> = {
  ink: "#eaf6f4", soft: "#7fa6a6", line: "#16434c", panel: "#0a2f38", night: "#062a31", brand: "#14b8a2", mint: "#6fe9d6", sun: "#ffc64d",
  rose: "#ff7d8b", violet: "#a78bfa", sky: "#5cb8ff", good: "#3ddc97", bad: "#ff6b6f",
};
const FLAT = new Set(["line", "panel", "ink", "soft", "night"]);
const mix = (hex: string, to: number, much: number) =>
  `rgb(${[1, 3, 5].map((i) => { const v = parseInt(hex.slice(i, i + 2), 16); return Math.round(v + (to - v) * much); }).join(",")})`;
const colour = (name?: string | null) => COLOURS[name ?? ""] ?? COLOURS.brand;

const EASE: Record<string, (x: number) => number> = {
  "": (x) => (x < 0.5 ? 4 * x * x * x : 1 - (-2 * x + 2) ** 3 / 2),
  l: (x) => x,
  o: (x) => 1 - (1 - x) ** 3,
  b: (x) => 1 + 2.2 * (x - 1) ** 3 + 1.2 * (x - 1) ** 2,
};

function at(keys: Key[], t: number): number {
  if (t < keys[0][0]) return keys[0][1];
  for (let i = keys.length - 1; i >= 0; i--) {
    if (t < keys[i][0]) continue;
    const next = keys[i + 1];
    if (!next) return keys[i][1];
    const x = (t - keys[i][0]) / (next[0] - keys[i][0]);
    return keys[i][1] + (next[1] - keys[i][1]) * (EASE[next[2] ?? ""] ?? EASE[""])(x);
  }
  return keys[0][1];
}

const REST: Record<string, number> = { o: 1, s: 1, rt: 0, d: 1 };
const seed = (i: number, k: number) => { const v = Math.sin(i * 12.9898 + k * 78.233) * 43758.5453; return v - Math.floor(v); };
const bounce = (v: number) => { const x = ((v % 2) + 2) % 2; return x > 1 ? 2 - x : x; };

/** Where the particle is when solid (0), liquid (1), gas (2), and in between. */
function particle(it: Item, i: number, m: number, clock: number): [number, number] {
  const r = it.r!, w = it.w! - 2 * r - 6, h = it.h! - 2 * r - 6, n = it.n!;
  const at3 = (kind: number): [number, number] => {
    if (kind === 0) {
      const col = i % 6, row = Math.floor(i / 6);
      return [(col - 2.5) * r * 2.25 + Math.sin(clock * 9 + i * 2) * 0.9, h / 2 - row * r * 2.25 + Math.cos(clock * 8 + i * 3) * 0.9];
    }
    if (kind === 1) {
      const cols = 9, col = i % cols, row = Math.floor(i / cols);
      return [(col - (cols - 1) / 2) * (w / (cols - 1)) * 0.98 + Math.sin(clock * 1.7 + i * 1.9) * 5, h / 2 - row * r * 2.1 + Math.cos(clock * 2.1 + i * 1.3) * 3];
    }
    return [(bounce(seed(i, 1) * 2 + clock * (0.35 + seed(i, 2) * 0.5)) - 0.5) * w, (bounce(seed(i, 3) * 2 + clock * (0.35 + seed(i, 4) * 0.5)) - 0.5) * h];
  };
  void n;
  const a = at3(Math.floor(Math.min(m, 1.999))), b = at3(Math.floor(Math.min(m, 1.999)) + 1), x = m - Math.floor(Math.min(m, 1.999));
  return [a[0] + (b[0] - a[0]) * x, a[1] + (b[1] - a[1]) * x];
}

const RTL = /[\u0590-\u08FF]/;
const FONT = '"Cairo Variable", Cairo, system-ui, "Segoe UI Emoji", sans-serif';

/** Words that fit: as many lines as allowed, then smaller letters. */
function fit(g: CanvasRenderingContext2D, it: Item): { lines: string[]; z: number } {
  for (let z = it.z!; ; z -= 0.5) {
    g.font = `${it.b === 0 ? 600 : 800} ${z}px ${FONT}`;
    const lines: string[] = [];
    let line = "";
    for (const word of it.t!.split(" ")) {
      const more = line ? `${line} ${word}` : word;
      if (line && g.measureText(more).width > it.mw!) { lines.push(line); line = word; } else line = more;
    }
    lines.push(line);
    if (z <= it.z! * 0.55 || (lines.length <= (it.ml ?? 1) && lines.every((l) => g.measureText(l).width <= it.mw!))) return { lines, z };
  }
}

function drawItem(g: CanvasRenderingContext2D, it: Item, t: number, clock: number) {
  const v = (p: "x" | "y" | "w" | "h" | "r" | "sw" | "m" | "o" | "s" | "rt" | "d") => {
    let x = it.a?.[p] ? at(it.a[p], t) : ((it[p as keyof Item] as number | undefined) ?? REST[p] ?? 0);
    const loop = it.l?.[p];
    if (loop) x += loop[0] * Math.sin(2 * Math.PI * (clock / loop[1] + loop[2]));
    return x;
  };
  // "s" and "rt" are not fields of an item, only things that move
  const s = it.a?.s || it.l?.s ? v("s") : 1, rt = it.a?.rt || it.l?.rt ? v("rt") : 0;
  const seen = (it.a?.o ? v("o") : 1) * (it.a?.o ? 1 : it.o ?? 1), o = Math.max(0, Math.min(1, seen));
  if (o < 0.004 || s <= 0) return;
  g.save();
  g.globalAlpha = o;
  g.translate(v("x"), v("y"));
  if (rt) g.rotate((rt * Math.PI) / 180);
  if (s !== 1) g.scale(s, s);
  g.lineCap = it.cap === 0 ? "butt" : "round";
  g.lineJoin = "round";
  const glow = (name?: string | null) => { if (it.g) { g.shadowColor = colour(name); g.shadowBlur = (it.g === 2 ? 34 : 15) * g.getTransform().a; } };
  const fill = (name: string, half: number) => {
    if (FLAT.has(name)) return colour(name);
    const x = g.createLinearGradient(-half * 0.4, -half, half * 0.4, half);
    x.addColorStop(0, mix(colour(name), 255, 0.24));
    x.addColorStop(1, mix(colour(name), 0, 0.16));
    return x;
  };
  if (it.k === "c" || it.k === "r") {
    const w = v("w"), h = v("h"), r = v("r");
    g.beginPath();
    if (it.k === "c") g.arc(0, 0, Math.max(0, r), 0, 7);
    else g.roundRect(-w / 2, -h / 2, Math.max(0, w), Math.max(0, h), Math.min(it.q ?? 0, Math.abs(w) / 2, Math.abs(h) / 2));
    if (it.f) { g.save(); glow(it.f); g.fillStyle = fill(it.f, it.k === "c" ? r : h / 2); g.fill(); g.restore(); }
    if (it.sw && it.c) { g.strokeStyle = colour(it.c); g.lineWidth = v("sw"); g.stroke(); }
  } else if (it.k === "p") {
    const pts = it.pts!, d = v("d");
    if (it.f) {
      g.beginPath();
      pts.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y)));
      g.closePath();
      g.fillStyle = colour(it.f);
      g.fill();
    }
    if (it.sw && it.c && d > 0.002) {
      const { line, tip, angle } = cut(it.close ? [...pts, pts[0]] : pts, d);
      const sw = v("sw");
      glow(it.c);
      g.strokeStyle = colour(it.c);
      g.lineWidth = sw;
      if (it.dash) g.setLineDash([sw * 2.2, sw * 2.6]);
      g.beginPath();
      line.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y)));
      g.stroke();
      if (it.h) {
        const a = 5 + sw * 1.7;
        g.setLineDash([]);
        g.translate(tip[0], tip[1]);
        g.rotate(angle);
        g.beginPath();
        g.moveTo(sw * 0.9, 0);
        g.lineTo(-a, -a * 0.72);
        g.lineTo(-a * 0.6, 0);
        g.lineTo(-a, a * 0.72);
        g.closePath();
        g.fillStyle = colour(it.c);
        g.fill();
      }
    }
  } else if (it.k === "t") {
    const { lines, z } = fit(g, it);
    g.direction = RTL.test(it.t!) ? "rtl" : "ltr";
    g.textAlign = it.al === -1 ? "left" : it.al === 1 ? "right" : "center";
    g.textBaseline = "middle";
    if (it.flip) g.scale(-1, 1);
    glow(it.c);
    g.fillStyle = colour(it.c);
    lines.forEach((l, i) => g.fillText(l, 0, (i - (lines.length - 1) / 2) * z * 1.32 + z * 0.06));
  } else if (it.k === "flow") {
    const all = length(it.pts!);
    glow(it.c);
    g.fillStyle = colour(it.c);
    for (let i = 0; i < it.n!; i++) {
      const { tip } = cut(it.pts!, ((i / it.n! + (clock * it.sp!) / all) % 1) || 0.0001);
      g.beginPath();
      g.arc(tip[0], tip[1], it.r!, 0, 7);
      g.fill();
    }
  } else if (it.k === "wave") {
    glow(it.c);
    g.strokeStyle = colour(it.c);
    g.lineWidth = it.sw!;
    g.beginPath();
    for (let x = 0; x <= it.w!; x += 3) g[x ? "lineTo" : "moveTo"](x, -it.A! * Math.sin((2 * Math.PI * (x - it.sp! * clock)) / it.L!));
    g.stroke();
  } else if (it.k === "gas") {
    const m = v("m");
    glow(it.c);
    for (let i = 0; i < it.n!; i++) {
      const [x, y] = particle(it, i, m, clock);
      g.beginPath();
      g.arc(x, y, it.r!, 0, 7);
      g.fillStyle = colour(it.c);
      g.fill();
    }
  }
  g.restore();
}

const length = (pts: [number, number][]) => pts.reduce((sum, p, i) => (i ? sum + Math.hypot(p[0] - pts[i - 1][0], p[1] - pts[i - 1][1]) : 0), 0);

/** The first part of a line, where it ends and which way it points there. */
function cut(pts: [number, number][], part: number) {
  let left = length(pts) * Math.min(1, part), angle = 0;
  const line: [number, number][] = [pts[0]];
  for (let i = 1; i < pts.length; i++) {
    const [x1, y1] = pts[i - 1], [x2, y2] = pts[i], len = Math.hypot(x2 - x1, y2 - y1);
    if (len > 0) angle = Math.atan2(y2 - y1, x2 - x1);
    if (len >= left) { const k = len ? left / len : 0; line.push([x1 + (x2 - x1) * k, y1 + (y2 - y1) * k]); break; }
    left -= len;
    line.push(pts[i]);
  }
  return { line, tip: line[line.length - 1], angle };
}

/** One picture: `t` seconds into the program; `clock` keeps what never stands still moving. */
export function paint(canvas: HTMLCanvasElement, p: Program, t: number, clock: number) {
  const g = canvas.getContext("2d");
  if (!g) return;
  const scale = canvas.width / p.w;
  g.setTransform(scale, 0, 0, scale, 0, 0);
  const back = g.createLinearGradient(0, 0, p.w * 0.5, p.h);
  back.addColorStop(0, "#0b4650");
  back.addColorStop(1, "#052229");
  g.fillStyle = back;
  g.fillRect(0, 0, p.w, p.h);
  for (const [x, y, r, c] of [[p.w * 0.12, p.h * 0.05, 130, "20,184,162"], [p.w * 0.95, p.h, 150, "124,98,220"]] as const) {
    const light = g.createRadialGradient(x, y, 0, x, y, r);
    light.addColorStop(0, `rgba(${c},.26)`);
    light.addColorStop(1, `rgba(${c},0)`);
    g.fillStyle = light;
    g.fillRect(0, 0, p.w, p.h);
  }
  g.fillStyle = "rgba(255,255,255,.05)";
  for (let x = 12; x < p.w; x += 24) for (let y = 11; y < p.h; y += 24) g.fillRect(x, y, 1.2, 1.2);
  for (const it of p.items) drawItem(g, it, t, clock);
}
