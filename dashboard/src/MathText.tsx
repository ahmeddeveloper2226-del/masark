import type { ReactNode } from "react";

/**
 * Text with formulas drawn like handwriting: raised powers (aᵇ), limits of ∫, fractions over a line, roots.
 * The app draws the same texts in mobile/lib/widgets/math_text.dart; the server writes them in one form
 * (backend/app/services/mathtext.py). Whatever is not understood stays as it was written.
 */
const UP = "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ᵃᵇᶜᵈᵉᶠᵍʰⁱʲᵏˡᵐⁿᵒᵖʳˢᵗᵘᵛʷˣʸᶻᴬᴮᴰᴱᴳᴴᴵᴶᴷᴸᴹᴺᴼᴾᴿᵀᵁⱽᵂᶿ";
const UP_IS = "0123456789+−=()abcdefghijklmnoprstuvwxyzABDEGHIJKLMNOPRTUVWθ";
const LOW = "₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎ₐₑₕᵢⱼₖₗₘₙₒₚᵣₛₜᵤᵥₓ";
const LOW_IS = "0123456789+−=()aehijklmnoprstuvx";
const GROUP = String.raw`\((?:[^()]|\((?:[^()]|\([^()]*\))*\))*\)`;
const SCRIPT = String.raw`(?:\{[^{}]*\}|${GROUP}|[+\-−]?\d+(?:\.\d+)?[πθ∞]?|[+\-−]?[^\s{}()])`;
const PIECE = new RegExp(
  String.raw`(?<top>${GROUP})\/(?<bottom>${GROUP})|(?<root>[√∛])(?<under>${GROUP}|[\w.]+)|\^(?<up>${SCRIPT})|_(?<low>${SCRIPT})|(?<ups>[${UP}]+)|(?<lows>[${LOW}]+)`, "gu");

const bare = (t: string) => (/^[({]/.test(t) ? t.slice(1, -1) : t);
const plain = (t: string, from: string, to: string) => [...t].map((c) => [...to][[...from].indexOf(c)]).join("");

function formula(t: string): ReactNode[] {
  const out: ReactNode[] = [];
  let last = 0;
  for (const m of t.matchAll(PIECE)) {
    const g = m.groups!, k = m.index;
    if (k > last) out.push(t.slice(last, k));
    if (g.top) out.push(<span key={k} className="frac"><span>{formula(bare(g.top))}</span><span>{formula(bare(g.bottom))}</span></span>);
    else if (g.root) out.push(<span key={k}>{g.root}<span className="root">{formula(bare(g.under))}</span></span>);
    else if (g.up || g.ups) out.push(<sup key={k}>{g.up ? formula(bare(g.up)) : plain(g.ups, UP, UP_IS)}</sup>);
    else out.push(<sub key={k}>{g.low ? formula(bare(g.low)) : plain(g.lows, LOW, LOW_IS)}</sub>);
    last = k + m[0].length;
  }
  if (last < t.length) out.push(t.slice(last));
  return out;
}

// a formula nobody marked: neighbouring words that hold a power, an integral, a root or a bracketed fraction
const LOOSE = new RegExp(String.raw`[^\s\u0600-\u06FF]*(?:\^|∫|√|\)\/\(|[${UP}${LOW}])\S*(?:\s+(?:[+\-−=×÷<>≤≥]|d[a-z]\b|\d[\d.]*[a-z]?(?=\s|$)|[a-z](?=[\s,.]|$)|[a-z]\([a-z]\))\S*)*`, "gu");

const ARABIC = /[\u0600-\u06FF]/;
const LTR_RUN = /[^\s\u0600-\u06FF«»]+(?: +[^\s\u0600-\u06FF«»]+)*/g;

/**
 * English and mathematics inside an Arabic sentence, as pieces that keep their own direction. Left alone the browser
 * guesses: "(c) 6" becomes "6 (c)" and "-4t" becomes "4t-". Same rules as arabicPieces() in the app.
 */
function arabic(t: string): ReactNode[] {
  const out: ReactNode[] = [];
  let last = 0;
  for (const m of t.matchAll(LTR_RUN)) {
    let at = m.index;
    for (const part of m[0].split(/(?<=[.:;!?]) +/)) {
      at = t.indexOf(part, at);
      let core = part, before;
      do { // punctuation, loose signs and open brackets belong to the Arabic sentence
        before = core;
        core = core.replace(/^[.,:;!?"'…]+|^[=+×÷·→–—−-]+(?=\s|$)/, "").replace(/(?:[\s.,:;!?"'…]+|\s[=+×÷·→–—−-]+|\()$/, "").trim();
      } while (core !== before);
      const count = (c: string) => core.split(c).length - 1;
      if (core.startsWith("(") && count("(") > count(")")) core = core.slice(1);
      if (core.endsWith(")") && count(")") > count("(")) core = core.slice(0, -1);
      const from = t.indexOf(core, at);
      if (core && /[A-Za-z\u0370-\u03FF\d]/.test(core) && !/^\(?[\d.,%]+\)?$/.test(core)) {
        const maths = core.length < 40 && (/[=<>≤≥≠≈±×÷+^√∫Σ|]|[A-Za-z]\(/.test(core) || LOOSE.test(core) || (/\d/.test(core) && !/[A-Za-z]{4,}/.test(core)));
        LOOSE.lastIndex = 0;
        out.push(t.slice(last, from), <bdi key={from} dir="ltr" className={maths ? "solid" : undefined}>{maths ? formula(core) : core}</bdi>);
        last = from + core.length;
      }
      at += part.length;
    }
  }
  out.push(t.slice(last));
  return out;
}

/** Too long for the middle of an Arabic sentence: a line of its own. */
const ownLine = (f: string) => {
  const n = f.replace(/[\s^_{}]|\)\/\(/g, "").length;
  return n > 20 || (n > 12 && /[=<>≤≥→∫Σ]/.test(f));
};

export default function MathText({ text }: { text: string }) {
  const parts = text.split("`");
  const marked = parts.length % 2 === 1;
  const ar = ARABIC.test(parts.filter((_, i) => i % 2 === 0).join(""));
  return (
    <>
      {(marked ? parts : [parts.join("")]).map((p, i) => {
        if (i % 2) {
          const rtl = ARABIC.test(p);
          return <bdi key={i} dir={rtl ? "rtl" : "ltr"} className={rtl ? "formula" : ar && ownLine(p) ? "formula own" : "formula solid"}>{formula(p)}</bdi>;
        }
        if (ar) return <span key={i}>{arabic(p)}</span>;
        const out: ReactNode[] = [];
        let last = 0;
        for (const m of p.matchAll(LOOSE)) {
          out.push(p.slice(last, m.index), <bdi key={m.index} dir="ltr">{formula(m[0])}</bdi>);
          last = m.index + m[0].length;
        }
        return <span key={i}>{out}{p.slice(last)}</span>;
      })}
    </>
  );
}
