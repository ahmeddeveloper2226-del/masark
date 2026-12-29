import { useEffect, useMemo, useRef, useState } from "react";
import Animation from "../Animation";
import type { Key, T } from "../i18n";
import MathText from "../MathText";
import type { Program } from "../stage";
import type { Film } from "../Stage3d";
import { Band, ErrorBox, Facts, Loading, Meta } from "../ui";
import { Act, pct, useLoad } from "../teacher/parts";
import type { FullLesson, Judged, Marked, Run, SchoolApi } from "./api";

interface Ctx { api: SchoolApi; t: T; r: Run; go: (d: string, data?: object) => Promise<void> }

/** #/training/<id>: a teacher's way through one training. What may happen next is decided by the server (services/teacher_paths). */
export function TrainingRun({ api, t, id }: { api: SchoolApi; t: T; id: string }) {
  const { value: r, setValue, error, reload } = useLoad(() => api.openTraining(id), [api, id]);
  const [failed, setFailed] = useState(false);
  const top = useRef<HTMLDivElement>(null);
  const busy = useRef(false);
  const go = async (d: string, data: object = {}) => {
    const now = await api.step(id, d, data);
    setValue(now);
    if (d === "next" || d === "redo") top.current?.scrollIntoView({ block: "start" });
  };
  const missing = !!r?.stage && !r.ready && r.status !== "done";
  useEffect(() => { // the material of a stage is written when somebody stands in front of it
    if (!missing || failed || busy.current) return;
    busy.current = true;
    api.step(id, "prepare", {}).then(setValue, () => setFailed(true)).finally(() => { busy.current = false; });
  }, [missing, failed, api, id, setValue]);
  const writing = r?.stage === "study" && r.study?.state === "writing";
  useEffect(() => { // the lesson is written in the background
    if (!writing) return;
    const timer = setInterval(() => { if (!busy.current) reload(); }, 6000);
    return () => clearInterval(timer);
  }, [writing]); // eslint-disable-line react-hooks/exhaustive-deps
  if (error && !r) return <ErrorBox t={t} error={error} retry={reload} />;
  if (!r) return <Loading t={t} />;
  const ctx: Ctx = { api, t, r, go };
  return (
    <div ref={top} className="training">
      <Band back={{ href: "#/", text: t("sc_back") }} title={<bdi>{r.title || r.topic}</bdi>}
        sub={<Facts items={[[t("l_school"), <bdi>{r.school}</bdi>], [t("l_subject"), r.subject_name], r.topic !== r.title && [t("l_topic"), r.topic], r.objective && [t("l_goal"), r.objective]]} />} />
      {!r.stage ? <p className="note">{t("tr_old", { n: pct(r.score) })}</p> : <>
        <Stages r={r} t={t} />
        {missing ? (failed
          ? <p className="note bad">{t("err_busy")} <button type="button" className="link" onClick={() => setFailed(false)}>{t("retry")}</button></p>
          : <><Loading t={t} /><p className="muted center">{t("tr_prepare")}</p></>)
          : <Stage key={`${r.stage}${r.at ?? ""}`} {...ctx} />}
        <Ask {...ctx} />
      </>}
    </div>
  );
}

function Stage(c: Ctx) {
  switch (c.r.stage) {
    case "baseline": return <Baseline {...c} />;
    case "skills": return <Skills {...c} />;
    case "example": return <Example {...c} />;
    case "sections": return <Sections {...c} />;
    case "final": return <Final {...c} />;
    case "map": return <MapStage {...c} />;
    case "study": return <Study {...c} />;
    case "test": return <Test {...c} />;
    case "design": return <Design {...c} />;
    case "class": return <ClassRoom {...c} />;
    default: return <Result {...c} />;
  }
}

function Stages({ r, t }: { r: Run; t: T }) {
  const at = r.status === "done" ? r.stages.length : r.stages.indexOf(r.stage!);
  const list = useRef<HTMLOListElement>(null);
  useEffect(() => { // on a phone the row is wider than the screen
    const ol = list.current!, li = ol.children[Math.min(at, r.stages.length - 1)] as HTMLElement;
    ol.scrollLeft = li.offsetLeft - (ol.clientWidth - li.offsetWidth) / 2;
  }, [at, r.stages.length]);
  return (
    <>
      <ol ref={list} className="stages" aria-label={t("tr_stages")}>{r.stages.map((s, i) => (
        <li key={s} data-done={i < at || undefined} aria-current={i === at ? "step" : undefined}><i aria-hidden>{i < at ? "✓" : i + 1}</i><span>{t(`st_${s}` as Key)}</span></li>
      ))}</ol>
      {r.lessons && r.lessons.length > 1 && r.stage !== "map" && r.stage !== "result" && (
        <p className="lesson-at"><span className="tag">{t("tr_lesson_n", { a: r.at! + 1, b: r.lessons.length })}</span> <b><bdi>{r.lessons[r.at!].name}</bdi></b></p>
      )}
    </>
  );
}

// ----------------------------------------------------------------------------- pieces
const programs = new Map<string, Promise<Program | Film | null>>();
/** The animation of a text, chosen by the server the first time somebody looks at it. */
function Visual({ api, t, id, text }: { api: SchoolApi; t: T; id: string; text: string }) {
  const [p, setP] = useState<Program | Film | null | undefined>();
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    setP(undefined);
    let on = true;
    const look = new IntersectionObserver(([x]) => {
      if (!x.isIntersecting) return;
      look.disconnect();
      if (!programs.has(text)) programs.set(text, api.trainingVisual(id, text).then((v) => v.animation, () => { programs.delete(text); return null; }));
      programs.get(text)!.then((v) => { if (on) setP(v); });
    }, { rootMargin: "300px" });
    look.observe(box.current!);
    return () => { on = false; look.disconnect(); };
  }, [api, id, text]);
  return <div ref={box}>{p ? <Animation program={p} t={t} /> : p === undefined ? <p className="small drawing">✏️ {t("tr_drawing")}</p> : null}</div>;
}

/** Text with "- " points, **bold** and lines of working. */
function Rich({ text }: { text: string }) {
  return <div className="rich" dir="auto">{text.split("\n").filter((x) => x.trim()).map((x, i) => {
    const board = /^\s*`[^`]+`\s*$/.test(x);
    return <p key={i} dir={board ? "ltr" : "auto"} className={board ? "own" : undefined}>
      {x.replace(/^\s*[-•]\s+/, "• ").split(/(\*\*[^*]+\*\*)/).map((y, k) => (y.startsWith("**") ? <b key={k}><MathText text={y.slice(2, -2)} /></b> : <MathText key={k} text={y} />))}</p>;
  })}</div>;
}

const LIMIT = 12 * 60;
/** Speak or write. A recording becomes text first, so the teacher sees what was heard before it is judged. */
function Say({ api, t, id, name, label, rows = 5, least = 20, send, button, voice = true }:
  { api: SchoolApi; t: T; id: string; name: string; label: string; rows?: number; least?: number; send: (text: string, seconds: number) => Promise<unknown>; button?: string; voice?: boolean }) {
  const key = `training:${id}:${name}`;
  const [text, setText] = useState(() => sessionStorage.getItem(key) ?? "");
  const [spoken, setSpoken] = useState(() => Number(sessionStorage.getItem(`${key}:s`)) || 0);
  const [state, setState] = useState<"idle" | "on" | "wait">("idle");
  const [sec, setSec] = useState(0);
  const [level, setLevel] = useState(0);
  const [note, setNote] = useState<Key | null>(null);
  const stop = useRef<() => void>(() => {});
  const alive = useRef(true);
  useEffect(() => { alive.current = true; return () => { alive.current = false; stop.current(); }; }, []);
  useEffect(() => { sessionStorage.setItem(key, text); sessionStorage.setItem(`${key}:s`, String(spoken)); }, [key, text, spoken]);

  const start = async () => {
    setNote(null);
    let mic: MediaStream;
    try { mic = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } }); } catch { return setNote("tr_mic_no"); }
    const type = ["audio/webm;codecs=opus", "audio/mp4", "audio/ogg"].find((x) => MediaRecorder.isTypeSupported(x));
    const rec = new MediaRecorder(mic, { mimeType: type, audioBitsPerSecond: 24000 });
    const bits: Blob[] = [], began = Date.now();
    const sound = new AudioContext(), ear = sound.createAnalyser();
    ear.fftSize = 256;
    sound.createMediaStreamSource(mic).connect(ear);
    const wave = new Uint8Array(ear.fftSize);
    const clock = setInterval(() => {
      const s = (Date.now() - began) / 1000;
      ear.getByteTimeDomainData(wave);
      setLevel(Math.min(1, Math.max(...wave.map((v) => Math.abs(v - 128))) / 50));
      setSec(Math.floor(s));
      if (s >= LIMIT) rec.stop();
    }, 120);
    rec.ondataavailable = (e) => { if (e.data.size) bits.push(e.data); };
    rec.onstop = async () => {
      clearInterval(clock);
      mic.getTracks().forEach((x) => x.stop());
      sound.close();
      if (!alive.current) return;
      const seconds = (Date.now() - began) / 1000;
      setState("wait");
      try {
        const got = await api.trainingSpeech(id, new Blob(bits, { type: rec.mimeType }), rec.mimeType.includes("mp4") ? "a.m4a" : rec.mimeType.includes("ogg") ? "a.ogg" : "a.webm");
        if (!alive.current) return;
        if (!got.text.trim()) setNote("tr_empty_rec");
        else { setText((old) => (old.trim() ? `${old.trim()} ${got.text}` : got.text)); setSpoken((old) => (text.trim() && !old ? 0 : old + seconds)); }
      } catch { if (alive.current) setNote("err_busy"); }
      if (alive.current) setState("idle");
    };
    stop.current = () => { if (rec.state !== "inactive") rec.stop(); };
    rec.start(1000);
    setSec(0);
    setState("on");
  };
  const canRecord = voice && typeof MediaRecorder !== "undefined" && !!navigator.mediaDevices;
  return (
    <form className="say" onSubmit={(e) => e.preventDefault()}>
      {canRecord && (state === "on" ? (
        <div className="recording" role="status">
          <span className="mic" style={{ scale: String(1 + level * 0.35) }} aria-hidden>🎙️</span>
          <b dir="ltr">{Math.floor(sec / 60)}:{String(sec % 60).padStart(2, "0")}</b>
          <button type="button" className="btn" onClick={() => stop.current()}>{t("tr_stop")}</button>
        </div>
      ) : <button type="button" className="btn ghost" disabled={state === "wait"} onClick={start}>{state === "wait" ? <><span className="spin" aria-hidden />{t("tr_listening")}</> : <>🎙️ {t("tr_rec")}</>}</button>)}
      <label>{label}<textarea dir="auto" rows={rows} maxLength={20000} value={text} onChange={(e) => { setText(e.target.value); if (!e.target.value.trim()) setSpoken(0); }} /></label>
      {spoken > 0 && <p className="small">{t("tr_check_text")}</p>}
      {note && <p className="note bad" role="status">{t(note)}</p>}
      <div><Act t={t} disabled={state !== "idle" || text.trim().length < least} run={async () => { await send(text.trim(), Math.round(spoken)); setText(""); setSpoken(0); }}>{button ?? t("tr_send")}</Act></div>
    </form>
  );
}

function Feedback({ t, m }: { t: T; m: Marked }) {
  return <p className={`note ${m.score >= 0.6 ? "good" : "bad"}`} dir="auto"><b>{pct(m.score)}</b> <MathText text={m.feedback} />{m.tries && m.tries > 1 ? <small> ({t("tr_tries", { n: m.tries })})</small> : null}</p>;
}

/** Four described levels for every point: filled = now, outlined mark = the first recording. */
export function Rubric({ t, now, before }: { t: T; now: Pick<Judged, "marks">; before?: Pick<Judged, "marks"> | null }) {
  return (
    <div className="rubric">
      {before && <p className="small legend"><i className="was" /> {t("tr_first")} <i className="is" /> {t("tr_last")}</p>}
      <dl>{Object.entries(now.marks).map(([k, v]) => (
        <div key={k}>
          <dt>{t(`c_${k}` as Key)}</dt>
          <dd aria-label={before ? `${before.marks[k]} → ${v} / 4` : `${v} / 4`}>
            {[1, 2, 3, 4].map((n) => <i key={n} data-on={n <= v || undefined} data-was={before && n === before.marks[k] ? true : undefined} style={{ animationDelay: `${n * 90}ms` }} />)}
            <b dir="ltr">{before && before.marks[k] !== v ? `${before.marks[k]} → ${v}` : v}</b>
          </dd>
        </div>
      ))}</dl>
    </div>
  );
}

export function JudgedView({ t, j, before }: { t: T; j: Judged; before?: Judged | null }) {
  const w = j.measured.wpm;
  return (
    <section className="judged">
      <p className="big-score"><b>{pct(j.score)}</b>{before && <span className="muted" dir="ltr">{pct(before.score)} → {pct(j.score)}</span>}
        <Meta items={[w ? `${t("tr_wpm", { n: w })}: ${t(w > 165 ? "tr_fast" : w < 90 ? "tr_slow" : "tr_ok_pace")}` : "", t("tr_asked", { n: j.measured.questions })]} /></p>
      <Rubric t={t} now={j} before={before} />
      <p className="small">{t("tr_rubric_note")}</p>
      <div className="two">
        {j.strengths.length > 0 && <div><h3>💪 {t("tr_strong")}</h3><ul className="dots">{j.strengths.map((x, i) => <li key={i} dir="auto"><MathText text={x} /></li>)}</ul></div>}
        <div><h3>🔧 {t("tr_fix")}</h3><ul className="list">{j.problems.map((x, i) => (
          <li key={i} dir="auto"><b><MathText text={x.say} /></b>{x.quote && <p className="small quote">{t("tr_you_said", { q: x.quote })}</p>}<p><MathText text={x.fix} /></p></li>
        ))}</ul></div>
      </div>
      <details><summary>{t("tr_why")}</summary><ul className="list">{Object.entries(j.why).map(([k, x]) => (
        <li key={k} dir="auto"><b>{t(`c_${k}` as Key)} ({j.marks[k]}/4)</b><p><MathText text={x.say} /></p>{x.quote && <p className="small quote">{t("tr_you_said", { q: x.quote })}</p>}</li>
      ))}</ul></details>
      {j.text && <details><summary>{t("tr_your_text")}</summary><p dir="auto" className="pre">{j.text}</p></details>}
    </section>
  );
}

function Ask({ api, t, r }: Ctx) {
  const [chat, setChat] = useState(r.chat), [can, setCan] = useState(r.can_ask), [text, setText] = useState("");
  if (r.stage === "test") return null;
  return (
    <details className="ask">
      <summary>💬 {t("tr_ask")}</summary>
      <ul className="list">{chat.map((m, i) => <li key={i} className={m.role === "ai" ? "ai" : ""}>{m.role === "ai" ? <><Rich text={m.text} />{i === chat.length - 1 && m.text.length > 160 && <Visual api={api} t={t} id={r.id} text={m.text} />}</> : <b dir="auto">{m.text}</b>}</li>)}</ul>
      {can && (
        <form className="row wrap" onSubmit={(e) => e.preventDefault()}>
          <label className="grow"><span className="sr">{t("tr_ask")}</span><textarea dir="auto" rows={2} maxLength={1200} placeholder={t("sc_run_ask_ph")} value={text} onChange={(e) => setText(e.target.value)} /></label>
          <Act t={t} disabled={text.trim().length < 2} run={async () => { const now = await api.ask(r.id, text.trim()); setChat(now.chat); setCan(now.can_ask); setText(""); }}>{t("sc_run_send")}</Act>
        </form>
      )}
    </details>
  );
}

const Next = ({ t, go, disabled }: Ctx & { disabled?: boolean }) => <p className="next"><Act t={t} disabled={disabled} run={() => go("next")}>{t("tr_next")}</Act></p>;

// ----------------------------------------------------------------------------- they know the lesson
function Baseline(c: Ctx) {
  const { api, t, r, go } = c;
  if (r.baseline) return <><JudgedView t={t} j={r.baseline} /><Next {...c} /></>;
  return (
    <section>
      <p className="lead">{t("tr_base_text")}</p>
      <Say api={api} t={t} id={r.id} name="baseline" label={t("tr_or_write")} rows={8} least={300} send={(text, seconds) => go("teach", { text, seconds })} />
      <p className="small">{t("tr_not_kept")}</p>
    </section>
  );
}

function Skills(c: Ctx) {
  const { api, t, r, go } = c;
  const list = r.skills!, done = list.filter((x) => x.done).length;
  const [open, setOpen] = useState(() => list.find((x) => !x.done)?.key ?? "");
  return (
    <section>
      <p className="lead">{t("tr_skills_text")}</p>
      <div className="tiles-pick">{list.map((k) => (
        <button key={k.key} type="button" aria-pressed={open === k.key} data-done={k.done ? true : undefined} onClick={() => setOpen(k.key)}>
          <b>{k.done ? "✓ " : ""}{t(`k_${k.key}` as Key)}</b><small>{k.done ? pct(k.done.best) : k.weak_one ? t("tr_need_it") : " "}</small></button>
      ))}</div>
      {list.filter((k) => k.key === open).map((k) => (
        <article key={k.key} className="skill">
          <h2>{t(`k_${k.key}` as Key)}</h2>
          <Animation program={k.animation} t={t} />
          <Rich text={k.idea} />
          <ol className="moves">{k.steps.map((x, i) => <li key={i} dir="auto"><MathText text={x} /></li>)}</ol>
          <div className="two versus">
            <div><h3>{t("tr_usual")}</h3><Rich text={k.weak} /></div>
            <div className="better"><h3>✨ {t("tr_better")}</h3><Rich text={k.strong} /></div>
          </div>
          <h3>🎯 {t("tr_your_turn")}</h3>
          <Rich text={k.task} />
          {k.done && <Feedback t={t} m={k.done} />}
          <Say api={api} t={t} id={r.id} name={`skill-${k.key}`} label={t(k.done ? "tr_again" : "tr_answer")} send={(text) => go("skill", { key: k.key, text })} />
        </article>
      ))}
      <p className="muted">{t("tr_done_n", { a: done, b: list.length })}</p>
      <Next {...c} disabled={done < list.length} />
    </section>
  );
}

function Model({ api, t, r }: Ctx) {
  return <ol className="model">{r.example!.map((s, i) => (
    <li key={i}>
      <h3><bdi><MathText text={s.title} /></bdi></h3>
      <Rich text={s.say} />
      <Visual api={api} t={t} id={r.id} text={s.say} />
      <p className="note" dir="auto"><b>{t("tr_works")}:</b> <MathText text={s.why} /></p>
    </li>
  ))}</ol>;
}

function Example(c: Ctx) {
  const { api, t, r, go } = c;
  return (
    <section>
      <p className="lead">{t("tr_example_text")}</p>
      <Model {...c} />
      <details><summary>{t("tr_past")}</summary><JudgedView t={t} j={r.baseline!} /></details>
      <h2>{t("tr_your_turn")}</h2>
      {r.compare && <Feedback t={t} m={r.compare} />}
      <Say api={api} t={t} id={r.id} name="compare" label={t("tr_compare")} least={40} send={(text) => go("compare", { text })} />
      {r.compare && <Next {...c} />}
    </section>
  );
}

function Sections(c: Ctx) {
  const { api, t, r, go } = c;
  const list = r.sections!;
  return (
    <section>
      <p className="lead">{t("tr_sections_text")}</p>
      <ol className="model">{list.map((s, i) => (
        <li key={i} data-closed={!s.open || undefined}>
          <h3>{s.passed && "✓ "}<bdi><MathText text={s.title} /></bdi> {s.done && <span className={`tag ${s.passed ? "st-resolved" : "st-weak"}`}>{pct(s.done.score)}</span>}</h3>
          <p dir="auto" className="muted">{t("tr_goal")}: <MathText text={s.goal} /></p>
          {s.open && <>
            {s.done && <details open={!s.passed}><summary>{t("tr_score")}</summary><JudgedView t={t} j={s.done} /></details>}
            <details><summary>{t("tr_model_say")}</summary><Rich text={r.example![i].say} /><Visual api={api} t={t} id={r.id} text={r.example![i].say} /></details>
            {!(s.passed && list[i + 1]?.done) && <Say api={api} t={t} id={r.id} name={`section-${i}`} label={t(s.done ? "tr_again" : "tr_or_write")} least={100} send={(text, seconds) => go("section", { index: i, text, seconds })} />}
          </>}
        </li>
      ))}</ol>
      <Next {...c} disabled={list.some((s) => !s.passed)} />
    </section>
  );
}

function Final({ api, t, r, go }: Ctx) {
  if (r.final) return <><p className="note good">🏁 {t("tr_done")}: {t("tr_from_to", { a: pct(r.baseline!.score), b: pct(r.final.score) })}</p><JudgedView t={t} j={r.final} before={r.baseline} /></>;
  return (
    <section>
      <p className="lead">{t("tr_final_text")}</p>
      <Say api={api} t={t} id={r.id} name="final" label={t("tr_or_write")} rows={8} least={300} send={(text, seconds) => go("teach", { text, seconds })} />
      <p className="small">{t("tr_not_kept")}</p>
    </section>
  );
}

// ----------------------------------------------------------------------------- they do not know the lessons yet
const FIELDS = ["goal", "ideas", "needs", "hard"] as const;
type Row = Record<(typeof FIELDS)[number], string> & { on: number[] };

/** The lessons from left to right (or right to left) by what they stand on; the arrows draw themselves. */
export function CurriculumMap({ t, names, full, mine, marks }: { t: T; names: string[]; full: FullLesson[]; mine?: Row[]; marks?: Marked[] }) {
  const [open, setOpen] = useState(0);
  const rtl = document.documentElement.dir === "rtl";
  const { pos, w, h } = useMemo(() => {
    const depth: number[] = [];
    full.forEach((x, i) => { depth[i] = x.on.length ? Math.max(...x.on.map((k) => depth[k])) + 1 : 0; });
    const cols = Math.max(...depth) + 1, at: number[] = Array(cols).fill(0);
    const place = full.map((_, i) => ({ x: depth[i], y: at[depth[i]]++ }));
    const W = Math.max(cols * 190, 340), H = Math.max(...at) * 78 + 12;
    return { w: W, h: H, pos: place.map((p) => ({ x: (rtl ? cols - 1 - p.x : p.x) * 190 + 85, y: p.y * 78 + 40 + ((Math.max(...at) - at[depth[place.indexOf(p)]]) * 78) / 2 })) };
  }, [full, rtl]);
  const x = full[open];
  return (
    <div className="map">
      <div className="map-scroll"><svg viewBox={`0 0 ${w} ${h}`} style={{ minInlineSize: Math.min(w, 700), maxInlineSize: w }} role="group" aria-label={t("tr_map_full")}>
        <defs><marker id="tip" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="11" markerHeight="11" markerUnits="userSpaceOnUse" orient="auto"><path d="M0 0 8 4 0 8z" /></marker></defs>
        {full.flatMap((l, i) => l.on.map((k) => {
          const a = pos[k], b = pos[i], s = rtl ? -1 : 1, x1 = a.x + 80 * s, x2 = b.x - 82 * s;
          return <path key={`${k}-${i}`} className="edge" data-on={i === open || k === open || undefined} pathLength={1} style={{ animationDelay: `${0.3 + i * 0.15}s` }} markerEnd="url(#tip)"
            d={`M${x1} ${a.y}C${x1 + 26 * s} ${a.y} ${x2 - 26 * s} ${b.y} ${x2} ${b.y}`} />;
        }))}
        {full.map((_, i) => (
          <foreignObject key={i} x={pos[i].x - 80} y={pos[i].y - 30} width={160} height={60}>
            <button type="button" aria-pressed={i === open} style={{ animationDelay: `${i * 0.12}s` }} onClick={() => setOpen(i)}><bdi>{names[i]}</bdi></button>
          </foreignObject>
        ))}
      </svg></div>
      <p className="small">{t("tr_map_tap")}</p>
      <div className="panel" aria-live="polite">
        <h3><bdi>{names[open]}</bdi> {marks && <span className={`tag ${marks[open].score >= 0.6 ? "st-resolved" : "st-weak"}`}>{pct(marks[open].score)}</span>}</h3>
        <dl className="facts">
          <div><dt>{t("tr_m_goal")}</dt><dd dir="auto"><MathText text={x.goal} /></dd></div>
          <div><dt>{t("tr_m_ideas")}</dt><dd className="chips">{x.ideas.map((y, i) => <span key={i} className="tag" dir="auto"><MathText text={y} /></span>)}</dd></div>
          <div><dt>{t("tr_m_needs")}</dt><dd dir="auto"><MathText text={x.needs.join("، ")} /></dd></div>
          <div><dt>🧗 {t("tr_m_hard")}</dt><dd dir="auto"><MathText text={x.hard} /></dd></div>
        </dl>
        {marks && <p className="note" dir="auto"><MathText text={marks[open].feedback} /></p>}
        {mine && <details><summary>{t("tr_yours")}</summary>{FIELDS.map((f) => <p key={f} dir="auto"><small>{t(`tr_m_${f}`)}</small> {mine[open][f]}</p>)}</details>}
      </div>
    </div>
  );
}

function MapStage(c: Ctx) {
  const { t, r, go } = c;
  const names = r.lessons!.map((x) => x.name), key = `training:${r.id}:map`;
  const [rows, setRows] = useState<Row[]>(() => {
    const old = JSON.parse(sessionStorage.getItem(key) ?? "null") as Row[] | null;
    return old?.length === names.length ? old : names.map(() => ({ goal: "", ideas: "", needs: "", hard: "", on: [] }));
  });
  useEffect(() => { sessionStorage.setItem(key, JSON.stringify(rows)); }, [key, rows]);
  if (r.map && r.full_map)
    return <section><h2>{t("tr_map_full")}: {pct(r.map.score)}</h2><CurriculumMap t={t} names={names} full={r.full_map} mine={r.map.mine} marks={r.map.marks} /><Next {...c} /></section>;
  const put = (i: number, v: Partial<Row>) => setRows(rows.map((x, k) => (k === i ? { ...x, ...v } : x)));
  const full = (x: Row) => FIELDS.every((f) => x[f].trim().length >= 3);
  return (
    <section>
      <p className="lead">{t("tr_map_text")}</p>
      {rows.map((x, i) => (
        <details key={i} className="panel map-row" open={i === 0}>
          <summary>{full(x) ? "✓" : i + 1} <b><bdi>{names[i]}</bdi></b> <small><bdi>{r.lessons![i].unit}</bdi></small></summary>
          {FIELDS.map((f) => <label key={f}>{t(`tr_m_${f}`)}<textarea dir="auto" rows={2} maxLength={600} value={x[f]} onChange={(e) => put(i, { [f]: e.target.value })} /></label>)}
          {i > 0 && <fieldset><legend>{t("tr_m_on")}</legend><div className="chips">{names.slice(0, i).map((n, k) => (
            <button key={k} type="button" className="chip" aria-pressed={x.on.includes(k)} onClick={() => put(i, { on: x.on.includes(k) ? x.on.filter((y) => y !== k) : [...x.on, k] })}><bdi>{n}</bdi></button>
          ))}</div></fieldset>}
        </details>
      ))}
      <p className="next"><Act t={t} disabled={!rows.every(full)} run={() => go("map", { map: rows })}>{t("tr_map_send")}</Act></p>
    </section>
  );
}

function Study(c: Ctx) {
  const { api, t, r, go } = c;
  const s = r.study!;
  const [part, setPart] = useState(0);
  const p = s.parts[part];
  return (
    <section>
      <p className="lead">{t("tr_study_text")}</p>
      {p ? (
        <article className="part">
          <p className="muted small" dir="ltr">{part + 1} / {s.parts.length}</p>
          <h2><bdi><MathText text={p.title} /></bdi></h2>
          <Rich text={p.text} />
          <Visual key={part} api={api} t={t} id={r.id} text={p.text} />
          <div className="row between">
            <button type="button" className="btn ghost" disabled={part === 0} onClick={() => setPart(part - 1)}>{t("tr_prev")}</button>
            <button type="button" className="btn ghost" disabled={part + 1 >= s.parts.length} onClick={() => setPart(part + 1)}>{t("tr_part_next")}</button>
          </div>
        </article>
      ) : s.state === "failed" ? <p className="note bad">{t("err_busy")}</p> : <><Loading t={t} /><p className="muted center">{t("tr_lesson_writing")}</p></>}
      <h2>⚠️ {t("tr_wrong")}</h2>
      <ul className="list">{s.wrong.map((x, i) => <li key={i}><p dir="auto"><b>«<MathText text={x.say} />»</b></p><Rich text={x.fix} /></li>)}</ul>
      <h2>🎯 {t("tr_tasks")}</h2>
      {s.tasks.map((k) => {
        const ok = (k.done?.best ?? 0) >= 0.6;
        return (
          <details key={k.key} className="panel" open={!!k.done && !ok}>
            <summary><b>{t(`tk_${k.key}` as Key)}</b> {k.done && <span className={`tag ${ok ? "st-resolved" : "st-weak"}`}>{t(ok ? "tr_task_ok" : "tr_task_more")}</span>}</summary>
            <Rich text={k.q} />
            {k.done && <Feedback t={t} m={k.done} />}
            {k.expect && <details><summary>{t("tr_expected")}</summary><Rich text={k.expect} /><Visual api={api} t={t} id={r.id} text={k.expect} /></details>}
            {!ok && <Say api={api} t={t} id={r.id} name={`task-${r.at}-${k.key}`} label={t(k.done ? "tr_again" : "tr_answer")} rows={3} least={5} send={(text) => go("task", { key: k.key, text })} />}
          </details>
        );
      })}
      <Next {...c} disabled={s.tasks.some((k) => (k.done?.best ?? 0) < 0.6)} />
    </section>
  );
}

function Test(c: Ctx) {
  const { api, t, r, go } = c;
  const { questions, result } = r.test!;
  const [a, setA] = useState<string[]>(() => questions.map(() => ""));
  return (
    <section>
      <p className="lead">{t("tr_test_text")}</p>
      {result && <p className={`note ${result.passed ? "good" : "bad"}`}>{t(result.passed ? "tr_test_ok" : "tr_test_no", { n: pct(result.score), d: pct(result.deep) })}</p>}
      <ol className="q-list">{questions.map((q, i) => (
        <li key={q.q} className="q">
          <span className="tag">{t(`q_${q.kind}` as Key)}</span>
          <Rich text={q.q} />
          {result ? <>
            <p dir="auto" className="pre muted">{result.marks[i].text || "—"}</p>
            <Feedback t={t} m={result.marks[i]} />
            <details><summary>{t("tr_expected")}</summary><Rich text={q.expect!} /><Visual api={api} t={t} id={r.id} text={q.expect!} /></details>
          </> : <label>{t("tr_answer")}<textarea dir="auto" rows={3} maxLength={3000} value={a[i] ?? ""} onChange={(e) => setA(questions.map((_, k) => (k === i ? e.target.value : a[k] ?? "")))} /></label>}
        </li>
      ))}</ol>
      {!result ? <p className="next"><Act t={t} disabled={a.every((x) => !x.trim())} run={() => go("test", { texts: a })}>{t("tr_test_send")}</Act></p>
        : result.passed ? <Next {...c} /> : <p className="next"><Act t={t} run={async () => { await go("again"); setA([]); }}>{t("tr_test_new")}</Act></p>}
    </section>
  );
}

function Design(c: Ctx) {
  const { t, r, go } = c;
  const { keys, result } = r.design!;
  const [a, setA] = useState<string[]>(() => keys.map((_, i) => result?.marks[i].text ?? ""));
  return (
    <section>
      <p className="lead">{t("tr_plan_text")}</p>
      {result && <p className={`note ${result.passed ? "good" : "bad"}`}><b>{pct(result.score)}</b></p>}
      <ol className="plan">{keys.map((k, i) => (
        <li key={k}>
          <label>{t(`p_${k}` as Key)}<textarea dir="auto" rows={3} maxLength={2500} value={a[i]} onChange={(e) => setA(a.map((x, n) => (n === i ? e.target.value : x)))} /></label>
          {result && <Feedback t={t} m={result.marks[i]} />}
        </li>
      ))}</ol>
      {result?.passed ? <Next {...c} /> : <p className="next"><Act t={t} disabled={a.some((x) => x.trim().length < 8)} run={() => go("design", { texts: a })}>{t("tr_plan_send")}</Act></p>}
    </section>
  );
}

/** The student: listens, thinks, wonders. What moves lies in layers of its own: moving parts inside one SVG lay the whole page out again in every frame. */
function Student({ mood }: { mood: "listens" | "thinks" | "asks" }) {
  return (
    <div className={`student ${mood}`} aria-hidden>
      <svg viewBox="0 0 120 120">
        <path className="desk" d="M8 108h104" />
        <path className="body" d="M34 106c0-22 12-30 26-30s26 8 26 30" />
        <circle className="face" cx="60" cy="48" r="26" />
        <path className="hair" d="M34 46c-2-22 14-30 27-29 14 0 27 9 25 29-6-10-14-14-26-14S40 36 34 46z" />
        <path className="mouth" d={mood === "asks" ? "M55 62a5 4 0 1 0 10 0a5 4 0 1 0-10 0" : "M53 62q7 4 14 0"} />
      </svg>
      <svg className="eyes" viewBox="0 0 120 120"><circle cx="51" cy="50" r="3" /><circle cx="69" cy="50" r="3" /></svg>
      <b className="mark">?</b>
    </div>
  );
}

function ClassRoom(c: Ctx) {
  const { api, t, r, go } = c;
  const k = r.class!;
  const [waiting, setWaiting] = useState(false);
  const end = useRef<HTMLLIElement>(null);
  useEffect(() => { if (k.chat.length) end.current?.scrollIntoView({ block: "nearest", behavior: "smooth" }); }, [k.chat.length]);
  if (k.result)
    return <section>
      <dl className="tiles"><div><dt>{t("d_teaching")}</dt><dd>{pct(k.result.teaching)}</dd></div><div><dt>{t("d_engagement")}</dt><dd>{pct(k.result.engagement)}</dd></div></dl>
      <JudgedView t={t} j={k.result} />
      <p className="next"><Act t={t} kind="btn ghost" run={() => go("again")}>{t("tr_class_again")}</Act> <Act t={t} run={() => go("next")}>{t("tr_next")}</Act></p>
    </section>;
  return (
    <section>
      <p className="lead">{t("tr_class_text")}</p>
      <Student mood={waiting ? "thinks" : k.chat.length ? "asks" : "listens"} />
      <ul className="class-talk">{k.chat.map((m, i) => <li key={i} ref={i === k.chat.length - 1 ? end : undefined} data-me={m.role === "teacher" || undefined}><small>{t(m.role === "teacher" ? "tr_you" : "tr_student")}</small><p dir="auto"><MathText text={m.text} /></p></li>)}</ul>
      {k.turns < k.most && <Say api={api} t={t} id={r.id} name={`class-${r.at}`} label={t("tr_say")} rows={3} least={2} button={t("sc_run_send")}
        send={async (text) => { setWaiting(true); try { await go("say", { text }); } finally { setWaiting(false); } }} />}
      <p className="row between wrap"><span className="muted">{t("tr_turn_n", { a: k.turns, b: k.least })}</span><Act t={t} kind="btn ghost" disabled={k.turns < k.least} run={() => go("end")}>{t("tr_end")}</Act></p>
    </section>
  );
}

const DIMS = ["knowledge", "teaching", "engagement"] as const;
export function Dimensions({ t, d }: { t: T; d: NonNullable<Run["result"]> }) {
  return (
    <div className="dims">{DIMS.map((k, i) => {
      const ok = d[k] >= 0.7;
      return (
        <figure key={k} data-ok={ok || undefined}>
          <svg viewBox="0 0 100 100" aria-hidden><circle cx="50" cy="50" r="42" /><circle className="ring" cx="50" cy="50" r="42" pathLength={100} strokeDasharray={`${d[k] * 100} 100`} style={{ animationDelay: `${i * 0.25}s` }} />
            <circle className="goal" cx="50" cy="50" r="42" pathLength={100} strokeDasharray="1.5 98.5" strokeDashoffset={-70} /></svg>
          <b>{pct(d[k])}</b><figcaption>{ok ? "✓ " : ""}{t(`d_${k}`)}</figcaption>
        </figure>
      );
    })}</div>
  );
}

function Result({ t, r, go }: Ctx) {
  const d = r.result!;
  return (
    <section>
      <h2>{d.approved ? `🎓 ${t("tr_approved")}` : t("tr_not_yet")}</h2>
      <Dimensions t={t} d={d} />
      <p className="small center">{t("tr_min")}</p>
      {d.approved ? <p className="note good">{t("tr_approved_text")}</p>
        : <><p className="note">{t("tr_redo_text", { d: d.low.map((x) => t(`d_${x}` as Key)).join("، "), l: r.lessons![d.redo!.lesson].name })}</p><p className="next"><Act t={t} run={() => go("redo")}>{t("tr_redo")}</Act></p></>}
      {d.lessons.length > 1 && <><h3>{t("tr_per_lesson")}</h3><ul className="list">{d.lessons.map((x, i) => (
        <li key={i}><b><bdi>{r.lessons![i].name}</bdi></b><Meta items={DIMS.map((k) => `${t(`d_${k}`)} ${pct(x[k])}`)} /></li>
      ))}</ul></>}
      {r.full_map && r.full_map.length > 1 && <details><summary>{t("tr_map_full")}</summary><CurriculumMap t={t} names={r.lessons!.map((x) => x.name)} full={r.full_map} /></details>}
    </section>
  );
}
