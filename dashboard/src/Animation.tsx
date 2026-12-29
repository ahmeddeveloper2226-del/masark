import { useEffect, useRef, useState } from "react";
import type { T } from "./i18n";
import MathText from "./MathText";
import { paint, type Program } from "./stage";
import Stage3d, { type Film } from "./Stage3d";

const calm = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
const AFTER = 6; // seconds that things still sway after the end

/** An animation that explains: it starts when it is seen, one sentence for every step, and any step can be played again. */
export default function Animation({ program: p, t }: { program: Program | Film; t: T }) {
  return "kind" in p ? <Stage3d film={p} t={t} key={JSON.stringify(p.params)} /> : <Flat program={p} t={t} />;
}

function Flat({ program: p, t }: { program: Program; t: T }) {
  const canvas = useRef<HTMLCanvasElement>(null), box = useRef<HTMLElement>(null);
  const now = useRef(0), clock = useRef(0), seen = useRef(false);
  const [playing, setPlaying] = useState(false);
  const [step, setStep] = useState(0);
  const [ended, setEnded] = useState(false);

  const draw = () => {
    const c = canvas.current;
    if (!c) return;
    const w = Math.round(c.clientWidth * Math.min(devicePixelRatio || 1, 2.5));
    if (w && c.width !== w) { c.width = w; c.height = Math.round((w * p.h) / p.w); }
    if (c.width) paint(c, p, now.current || (p.steps[1]?.t ?? p.d) - 0.05, clock.current); // not started yet: its first picture, not an empty stage
  };

  useEffect(() => {
    now.current = 0; seen.current = false; setStep(0); setEnded(false); setPlaying(false);
    draw();
    document.fonts?.ready.then(draw);
    const size = new ResizeObserver(draw);
    size.observe(canvas.current!);
    const look = new IntersectionObserver(([x]) => {
      if (!x.isIntersecting) setPlaying(false);
      else if (!seen.current) {
        seen.current = true;
        if (calm()) { now.current = p.d; setStep(p.steps.length - 1); setEnded(true); draw(); } else setPlaying(true);
      }
    }, { threshold: 0.55 });
    look.observe(box.current!);
    return () => { size.disconnect(); look.disconnect(); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [p]);

  useEffect(() => {
    if (!playing) return;
    let frame = 0, last = performance.now();
    const tick = (at: number) => {
      const dt = Math.min(0.1, (at - last) / 1000);
      last = at;
      now.current += dt;
      clock.current += dt;
      setStep(p.steps.findLastIndex((x) => x.t <= now.current + 0.001));
      if (now.current >= p.d) setEnded(true);
      draw();
      if (now.current >= p.d + AFTER) setPlaying(false); else frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [playing, p]);

  const go = (i: number) => { now.current = p.steps[i].t; setStep(i); setEnded(false); setPlaying(true); };
  const press = () => (ended ? go(0) : setPlaying(!playing));
  const name = t(ended ? "an_again" : playing ? "an_pause" : "an_play");
  const say = p.steps[step]?.say;
  return (
    <figure className="anim" ref={box}>
      <canvas ref={canvas} style={{ aspectRatio: `${p.w} / ${p.h}` }} role="img" aria-label={p.steps.map((x) => x.say).filter(Boolean).join(" ") || t("an_label")} onClick={press} />
      <figcaption>
        <div className="anim-bar">
          <button type="button" onClick={press} aria-label={name} title={name}>{ended ? "↻" : playing ? "❚❚" : "▶"}</button>
          {p.steps.length > 1 && p.steps.map((_, i) => (
            <button key={i} type="button" className="anim-step" aria-label={t("an_step", { n: i + 1 })} aria-current={i === step ? "step" : undefined} data-done={i < step || undefined} onClick={() => go(i)}><i /></button>
          ))}
        </div>
        {p.steps.some((x) => x.say) && <p dir="auto" key={step}>{say ? <MathText text={say} /> : " "}</p>}
      </figcaption>
    </figure>
  );
}
