import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import type { Key, T } from "./i18n";

/** The pictures of the dashboards: subjects by colour, levels as rings, a class as a road. The number is always written too. */

const pc = (v: number) => `${Math.round(v * 100)}%`;
export const levelOf = (v: number) => (v < 0.5 ? "low" : v < 0.7 ? "mid" : "high"); // the server's own limits

// ---------------------------------------------------------------- subjects
const HUE: Record<string, number> = { math: 190, statistics: 200, physics: 255, chemistry: 300, biology: 145, arabic: 55, english: 235, english_plus: 235, french: 340, history: 75, geography: 165, geology: 45, philosophy: 280, psychology: 320, economics: 215, religion: 120, science: 150, integrated_science: 150, social_studies: 75 };
const SIGN: Record<string, string> = { math: "√x", statistics: "%", physics: "Ω", chemistry: "H₂O", arabic: "ض", english: "Aa", english_plus: "Aa+", french: "Fr" };
const LEAF = "M5 19C5 9 11 5 20 4c0 10-5 15-13 14M5 21c1-6 4-9 9-11", FLASK = "M9.5 3h5M10.5 3v6L5 19a1.5 1.5 0 0 0 1.3 2h11.4a1.5 1.5 0 0 0 1.3-2L13.5 9V3M7.5 15h9", GLOBE = "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18ZM3 12h18M12 3c3 2.6 4 5.6 4 9s-1 6.4-4 9c-3-2.6-4-5.6-4-9s1-6.4 4-9Z",
  BOOK = "M12 6c-2-1.6-5-2-8-2v14c3 0 6 .4 8 2 2-1.6 5-2 8-2V4c-3 0-6 .4-8 2ZM12 6v14", BULB = "M9 18h6M10 21h4M8.5 15A6 6 0 1 1 15.500 15c-.6.7-.9 1.600-1 3h-5c-.1-1.400-.4-2.300-1-3Z", ROCK = "M3 19 9 7l4 7 2.500-4L21 19Z", COLUMN = "M4 21h16M5 8h14L12 3ZM7 8v10M12 8v10M17 8v10M5 18h14";
const DRAWN: Record<string, string> = { biology: LEAF, science: FLASK, integrated_science: FLASK, geography: GLOBE, social_studies: GLOBE, philosophy: BULB, psychology: BULB, geology: ROCK, history: COLUMN };
export const subjectHue = (slug: string) => ({ "--hue": HUE[slug] ?? 215 }) as React.CSSProperties;
export const SubjectMark = ({ slug }: { slug: string }) => (
  <span className="mark-tile" style={subjectHue(slug)} aria-hidden>{SIGN[slug] ? <span dir="ltr">{SIGN[slug]}</span> : <svg viewBox="0 0 24 24"><path d={DRAWN[slug] ?? BOOK} /></svg>}</span>
);

/** The first letters of a person, always in the same colour. */
export function Avatar({ name }: { name: string }) {
  const bare = name.replace(/^(Mr|Mrs|Ms|Dr|أ|د)\.? /, "").trim(), words = bare.split(/\s+/);
  const hue = [190, 255, 300, 75, 145, 340, 230][[...bare].reduce((n, c) => n + c.codePointAt(0)!, 0) % 7];
  return <span className="face-tile" style={{ "--hue": hue } as React.CSSProperties} aria-hidden>{/[\u0600-\u06ff]/.test(bare) ? words[0].slice(0, 1) : words.slice(0, 2).map((w) => w[0]).join("").toUpperCase()}</span>;
}

// ---------------------------------------------------------------- levels
/** A result from 0 to 1 as a ring with its number inside. */
export function Ring({ value, label }: { value: number | null | undefined; label: string }) {
  if (value == null) return <span className="ring" data-none><b aria-label={`${label}: —`}>—</b></span>;
  return (
    <span className="ring" data-level={levelOf(value)} role="img" aria-label={`${label}: ${pc(value)}`}>
      <svg viewBox="0 0 40 40" aria-hidden><circle cx="20" cy="20" r="17" />{value > 0 && <circle className="on" cx="20" cy="20" r="17" pathLength={100} strokeDasharray={`${Math.min(100, value * 100)} 100`} />}</svg>
      <b dir="ltr" aria-hidden>{pc(value)}</b>
    </span>
  );
}

const ZONES = ["low", "mid", "high"] as const;
/** Where every student stands between 0 and 100: one face each, over its ten. */
export function Spread({ people, t }: { people: { id: string; name: string; level: number | null | undefined; href?: string }[]; t: T }) {
  const known = people.filter((p) => p.level != null).sort((a, b) => b.level! - a.level!);
  const tens = Array.from({ length: 10 }, (_, i) => known.filter((p) => Math.min(9, Math.floor(p.level! * 10 + 1e-9)) === i));
  const count = (z: string) => known.filter((p) => levelOf(p.level!) === z).length;
  return (
    <div className="spread" data-many={tens.some((x) => x.length > 7) || undefined}>
      <div className="spread-plot">{tens.map((x, i) => (
        <ul key={i} data-level={levelOf(i / 10 + 0.05)}>{x.map((p) => {
          const text = `${p.name}: ${pc(p.level!)}`;
          return <li key={p.id} title={text}>{p.href ? <a className="plain" href={p.href} aria-label={text}><Avatar name={p.name} /></a> : <span role="img" aria-label={text}><Avatar name={p.name} /></span>}</li>;
        })}</ul>
      ))}</div>
      <div className="spread-road" aria-hidden>{tens.map((_, i) => <i key={i} data-level={levelOf(i / 10 + 0.05)}><small>{i * 10}</small></i>)}<small className="last">100</small></div>
      <ul className="spread-key">{ZONES.map((z) => <li key={z} data-level={z}><b className="num">{count(z)}</b> {t(`v_${z}` as Key)}</li>)}
        {known.length < people.length && <li><b className="num">{people.length - known.length}</b> {t("v_none")}</li>}</ul>
    </div>
  );
}

// ---------------------------------------------------------------- the road
export interface Stop { id: string; name: string; value: number | null; tip: string }
/** The average over time as a road. A time without results is no zero: the road there is only dashed. */
export function Road({ stops, label }: { stops: Stop[]; label: string }) {
  const x = (i: number) => (stops.length < 2 ? 50 : (i / (stops.length - 1)) * 100), y = (v: number) => 100 - v * 100;
  const known = stops.map((s, i) => ({ ...s, i })).filter((s) => s.value != null) as (Stop & { i: number; value: number })[];
  const parts = known.slice(1).map((b, k) => {
    const a = known[k], m = (x(a.i) + x(b.i)) / 2;
    return { gap: b.i - a.i > 1, d: `C${m} ${y(a.value)} ${m} ${y(b.value)} ${x(b.i)} ${y(b.value)}`, from: `M${x(a.i)} ${y(a.value)}` };
  });
  const line = known.length ? `M${x(known[0].i)} ${y(known[0].value)}${parts.map((p) => p.d).join("")}` : "";
  const last = known[known.length - 1];
  return (
    <figure className="road" dir="ltr" aria-label={label}>
      <div className="road-plot">
        {[100, 50, 0].map((n) => <span key={n} className="road-grid" style={{ insetBlockEnd: `${n}%` }}><small>{n}</small></span>)}
        <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden>
          <defs><linearGradient id="road-fill" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stopColor="#6fe9d6" stopOpacity=".32" /><stop offset="1" stopColor="#6fe9d6" stopOpacity="0" /></linearGradient></defs>
          {known.length > 1 && <path fill="url(#road-fill)" d={`${line}L${x(last.i)} 100L${x(known[0].i)} 100Z`} />}
          <path className="road-bed" d={line} />
          {parts.map((p, k) => <path key={k} className={p.gap ? "road-line gap" : "road-line"} d={p.from + p.d} />)}
        </svg>
        <ol>{stops.map((s, i) => (
          <li key={s.id} style={{ left: `${x(i)}%` }} tabIndex={0} aria-label={s.tip} data-now={s === stops[last?.i] || undefined}>
            {s.value != null && <><i style={{ insetBlockEnd: `${s.value * 100}%` }} /><b style={{ insetBlockEnd: `${s.value * 100}%` }}>{Math.round(s.value * 100)}</b></>}
            <time>{s.name}</time><span className="road-tip" dir="auto" role="presentation">{s.tip}</span>
          </li>
        ))}</ol>
      </div>
    </figure>
  );
}

export interface Big { label: string; value: React.ReactNode; note?: React.ReactNode }
/** The top of an overview, inside the dark band: its numbers, and the road beside them. */
export function Hero({ numbers, title, stops }: { numbers: (Big | false)[]; title: string; stops: Stop[] }) {
  return (
    <div className="hero">
      <dl>{numbers.map((n) => n && <div key={n.label}><dt>{n.label}</dt><dd>{n.value}</dd>{n.note && <small>{n.note}</small>}</div>)}</dl>
      <div className="hero-road"><h2>{title}</h2><Road stops={stops} label={title} /></div>
    </div>
  );
}

const small = matchMedia("(max-width: 64rem)");
/** Puts the top of a section into the band of the page; where the menu is a row (tablet, phone) it stays a card under that menu. */
export function InBand({ children }: { children: React.ReactNode }) {
  const [slot, setSlot] = useState<HTMLElement | null>(null);
  const [row, setRow] = useState(small.matches);
  useEffect(() => {
    setSlot(document.getElementById("band-slot"));
    const turn = () => setRow(small.matches);
    small.addEventListener("change", turn);
    return () => small.removeEventListener("change", turn);
  }, []);
  if (row) return <div className="band band-card">{children}</div>;
  return slot && createPortal(children, slot);
}

/** Many people: the first six are enough to start with, the rest open on demand. */
export function PeopleGrid({ children, t }: { children: React.ReactNode[]; t: T }) {
  return (
    <>
      <ul className="people-grid">{children.slice(0, 6)}</ul>
      {children.length > 6 && <details className="no-print"><summary>{t("v_rest", { n: children.length - 6 })}</summary><ul className="people-grid">{children.slice(6)}</ul></details>}
    </>
  );
}
