import { useEffect, useRef, useState } from "react";
import type { T } from "./i18n";
import MathText from "./MathText";

/** An animation in three dimensions: {kind, params} for the player on the server (backend/app/stage), and one sentence for every step. */
export type Film = { v: 3; kind: string; params: unknown; say: string[]; style: string };
type Told = { hello?: true; ready?: true; steps?: number[]; step?: number; playing?: boolean; ended?: boolean; fail?: string; lost?: true };
const calm = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

/** The player lives in a frame while it is near the screen, so a long page never holds many of them. */
export default function Stage3d({ film, t }: { film: Film; t: T }) {
  const box = useRef<HTMLElement>(null), frame = useRef<HTMLIFrameElement>(null);
  const [near, setNear] = useState(false);
  const [state, setState] = useState({ ready: false, playing: false, ended: false, step: 0, broken: false });
  const seen = useRef(false), shown = useRef(false), at = useRef(0);
  const tell = (name: string, value?: unknown) => frame.current?.contentWindow?.postMessage({ do: name, value }, location.origin);

  useEffect(() => {
    const close = new IntersectionObserver(([x]) => setNear(x.isIntersecting), { rootMargin: "300px" });
    const look = new IntersectionObserver(([x]) => { shown.current = x.isIntersecting; if (!x.isIntersecting) tell("pause"); else begin(); }, { threshold: 0.55 });
    close.observe(box.current!); look.observe(box.current!);
    return () => { close.disconnect(); look.disconnect(); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const ready = useRef(false);
  const begin = () => {
    if (!ready.current || seen.current) return;
    seen.current = true;
    tell(calm() ? "end" : "play");
  };
  useEffect(() => {
    if (!near) { ready.current = false; setState((s) => ({ ...s, ready: false, playing: false })); return; }
    const hear = (e: MessageEvent) => {
      if (e.origin !== location.origin || e.source !== frame.current?.contentWindow || typeof e.data?.stage !== "string") return;
      const m = JSON.parse(e.data.stage) as Told;
      if (m.hello) tell("load", { kind: film.kind, params: film.params, say: film.say });
      if (m.ready) { ready.current = true; if (seen.current) tell("seek", (m.steps?.[at.current] ?? 0) + 0.01); setState((s) => ({ ...s, ready: true })); if (shown.current) begin(); }
      if (m.step !== undefined && ready.current) { at.current = m.step; setState((s) => ({ ...s, step: m.step! })); }
      if (m.playing !== undefined) setState((s) => ({ ...s, playing: m.playing!, ended: !!m.ended }));
      if (m.fail || m.lost) setState((s) => ({ ...s, broken: true }));
    };
    addEventListener("message", hear);
    return () => removeEventListener("message", hear);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [near, film]);

  const press = () => (state.playing ? tell("pause") : tell("play"));
  const name = t(state.ended ? "an_again" : state.playing ? "an_pause" : "an_play");
  const say = film.say[state.step];
  if (state.broken) return <figure className="anim"><figcaption>{film.say.map((x, i) => <p dir="auto" key={i}><MathText text={x} /></p>)}</figcaption></figure>;
  return (
    <figure className="anim" ref={box}>
      <div className="anim-stage" data-ready={state.ready || undefined}>
        {near && <iframe ref={frame} src="/stage/player" title={film.say.join(" ") || t("an_label")} tabIndex={-1} />}
      </div>
      <figcaption>
        <div className="anim-bar">
          <button type="button" onClick={press} disabled={!state.ready} aria-label={name} title={name}>{state.ended ? "↻" : state.playing ? "❚❚" : "▶"}</button>
          {film.say.length > 1 && film.say.map((_, i) => (
            <button key={i} type="button" className="anim-step" aria-label={t("an_step", { n: i + 1 })} aria-current={i === state.step ? "step" : undefined} data-done={i < state.step || undefined} onClick={() => tell("step", i)}><i /></button>
          ))}
        </div>
        {film.say.some(Boolean) && <p dir="auto" key={state.step}>{say ? <MathText text={say} /> : " "}</p>}
      </figcaption>
    </figure>
  );
}
