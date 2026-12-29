import { useEffect, useRef, useState } from "react";
import type { ApiError } from "../api";
import { gradeName, type Key } from "../i18n";
import MathText from "../MathText";
import { Band, Box, ErrorBox, Facts, Icon, Line, Loading, Meta, Meter } from "../ui";
import type { ClassData, Level, QType, Question, Results, Sheet, Work, WorkSummary } from "./api";
import { go } from "./Home";
import { OrderMaterials, useOrders } from "./Orders";
import { Act, num, pct, targetReady, toIso, toLocal, Topics, useLoad, useTopics, when, Who, why, type Ctx } from "./parts";

type Written = Exclude<QType, "file">; // what can be written; a file is uploaded
const TYPES: Written[] = ["choice", "truefalse", "short", "long"];
const size = (n: number) => (n < 1048576 ? `${Math.max(1, Math.round(n / 1024))} KB` : `${(n / 1048576).toFixed(1)} MB`);
const ready = (q: Question) => !!q.q.trim() && !!q.answer && (q.type !== "choice" || (q.choices.length >= 2 && q.choices.includes(q.answer)));

// ---------------------------------------------------------------- the list of a class
export function WorkList({ ctx, cls }: { ctx: Ctx; cls: ClassData }) {
  const { api, t, lang } = ctx;
  const { value: list, error, reload } = useLoad(() => api.workList(cls.id), [api, cls.id]);
  const orders = useOrders(ctx, cls);
  const make = (kind: "homework" | "exam") => async () => go(`/w/${(await api.newWork(cls.id, kind, t(kind === "exam" ? "untitled_ex" : "untitled_hw"))).id}`);
  const facts = (w: WorkSummary): React.ComponentProps<typeof Line>["facts"] => {
    const later = w.status === "sent" && w.starts_at && new Date(w.starts_at) > new Date();
    return [
      [t(w.count > 0 ? "l_questions" : "l_files"), w.count || w.file_count],
      [t("l_marks"), num(w.total)],
      later ? [t("l_starts"), when(w.starts_at!, lang)] : [t("l_due"), w.due_at ? when(w.due_at, lang) : t("l_empty_date")],
      [t("l_handed"), w.status === "sent" ? <bdi dir="ltr">{w.handed_in}/{w.students}</bdi> : "—"],
      [t("l_average"), pct(w.average)],
    ];
  };
  return (
    <>
      <Box title={t("l_list")} icon="work" flush actions={<><Act t={t} kind="btn sm" run={make("homework")}>{t("new_homework")}</Act><Act t={t} kind="btn sm ghost" run={make("exam")}>{t("new_exam")}</Act></>}>
        {error ? <ErrorBox t={t} error={error} retry={reload} /> : !list ? <Loading t={t} /> : list.length === 0 ? <div className="blank"><b>{t("no_work")}</b><p className="muted">{t("no_work_text")}</p></div> : (
          <ul className="lines">{list.map((w) => (
            <Line key={w.id} href={`#/w/${w.id}`} icon={w.kind === "exam" ? "exam" : "work"} name={w.title} sub={t(`kind_${w.kind}`)} facts={facts(w)}
              end={w.status === "draft" ? <span className="tag">{t("draft")}</span> : w.to_check > 0 && <span className="tag st-weak">{t("to_check_n", { n: w.to_check })}</span>} />
          ))}</ul>
        )}
      </Box>
      {orders.value && <OrderMaterials ctx={ctx} cls={cls} page={orders.value} changed={async () => { await orders.reload(); await reload(); }} />}
    </>
  );
}

// ---------------------------------------------------------------- one homework / exam
export function WorkPage({ ctx, id, student }: { ctx: Ctx; id: string; student?: string }) {
  const { api, t } = ctx;
  const { value: w, setValue, error, reload } = useLoad(() => api.work(id), [api, id]);
  const { value: cls } = useLoad(() => (w ? api.class(w.class_id) : Promise.resolve(null)), [api, w?.class_id]);
  return (
    <main className="page">
      {!w && <Band title="…" />}
      {error ? <ErrorBox t={t} error={error} retry={reload} /> : !w || !cls ? <Loading t={t} />
        : w.status === "draft" ? <Draft key={w.id} ctx={ctx} cls={cls} first={w} sent={setValue} /> : <Sent ctx={ctx} cls={cls} w={w} student={student} changed={setValue} />}
    </main>
  );
}

const fields = (w: Work) => ({ title: w.title, kind: w.kind, note: w.note, questions: w.questions, file_marks: w.file_marks ?? 10, file_topic: w.file_topic, target: w.target, starts_at: w.starts_at, due_at: w.due_at, minutes: w.minutes, lecture_id: w.lecture_id });

/** Everything saves itself a moment after the last change, so nothing is lost. */
function Draft({ ctx, cls, first, sent }: { ctx: Ctx; cls: ClassData; first: Work; sent: (w: Work) => void }) {
  const { api, t, lang } = ctx;
  const [w, setW] = useState(first);
  const [state, setState] = useState<"saved" | "saving" | string>("saved");
  const [tool, setTool] = useState<"ai" | "photo" | "key" | null>(null);
  const [tried, setTried] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [fileNote, setFileNote] = useState<string | null>(null);
  const timer = useRef(0);
  const latest = useRef(w);
  latest.current = w;

  const save = async () => {
    clearTimeout(timer.current);
    timer.current = 0;
    const now = latest.current;
    if (!now.title.trim() || !targetReady(now.target)) return;
    setState("saving");
    try { await api.saveWork(now.id, fields(now)); setState(timer.current ? "saving" : "saved"); } catch (e) { setState(why(e, t)); throw e; }
  };
  const change = (part: Partial<Work>) => {
    setW((old) => ({ ...old, ...part }));
    setState("saving");
    clearTimeout(timer.current);
    timer.current = window.setTimeout(() => save().catch(() => {}), 1200);
  };
  useEffect(() => {
    const leave = (e: BeforeUnloadEvent) => { if (timer.current) e.preventDefault(); };
    addEventListener("beforeunload", leave);
    return () => { removeEventListener("beforeunload", leave); if (timer.current) { clearTimeout(timer.current); api.saveWork(latest.current.id, fields(latest.current)).catch(() => {}); } };
  }, [api]);
  const reading = w.reading === "reading";
  useEffect(() => { // photos are read on the server: look every few seconds
    if (!reading) return;
    const poll = setInterval(() => api.work(w.id).then((x) => { if (x.reading !== "reading") setW((old) => ({ ...old, reading: x.reading, questions: x.questions })); }, () => {}), 4000);
    return () => clearInterval(poll);
  }, [api, reading, w.id]);

  const set = (i: number, part: Partial<Question>) => change({ questions: w.questions.map((q, k) => (k === i ? { ...q, ...part } : q)) });
  const add = (qs: Question[]) => { change({ questions: [...latest.current.questions, ...qs] }); setTool(null); };
  const missing = w.questions.filter((q) => q.q.trim() && !q.answer).length;
  const total = w.questions.reduce((n, q) => n + q.marks, 0);
  const exam = w.kind === "exam";
  const whole = w.questions.length === 0 && w.files.length > 0; // the file itself is the homework
  const took = (x: Work) => setW((old) => ({ ...old, files: x.files }));
  return (
    <>
      <Band back={{ href: `#/c/${w.class_id}/work`, text: cls.name }} title={t(`kind_${w.kind}`)} sub={<Facts items={[[t("l_status"), t("draft")], [t("l_subject"), cls.subject_name], [t("l_year"), gradeName(cls.grade, lang, t)]]} />}>
        <span className="save-state" role="status">{state === "saved" ? t("saved") : state === "saving" ? t("saving") : state}</span>
      </Band>
      <div className="cols wide-first">
        <div>
        <Box className="title-box"><label className="title-field"><span className="sr">{t("title_ph")}</span><input maxLength={120} placeholder={t("title_ph")} value={w.title} onChange={(e) => change({ title: e.target.value })} /></label></Box>
        <Box title={t("l_write")} note={t("l_write_note")} icon="pen">
          <div className="tools">
            {([["ai", "ai_write", "sessions"], ["photo", "from_photo", "photo"]] as const).map(([k, label, icon]) => <button key={k} aria-expanded={tool === k} disabled={reading} onClick={() => setTool(tool === k ? null : k)}><Icon name={icon} />{t(label)}</button>)}
            <button disabled={reading} onClick={() => add([{ id: newId(), type: "short", q: "", choices: [], answer: "", scheme: "", marks: 2, topic_id: null, difficulty: "medium" }])}><Icon name="pen" />{t("by_hand")}</button>
            {w.questions.length > 0 && <button aria-expanded={tool === "key"} disabled={reading} onClick={() => setTool(tool === "key" ? null : "key")}><Icon name="key" />{t("key_photo")}</button>}
          </div>
          {tool === "ai" && <AskAi ctx={ctx} cls={cls} w={w} add={add} />}
          {(tool === "photo" || tool === "key") && (
            <div className="panel">
              <p className="muted small">{t("photos_hint")}</p>
              <input type="file" accept="image/*" multiple aria-label={t(tool === "key" ? "key_photo" : "from_photo")} onChange={async (e) => {
                const files = [...(e.target.files ?? [])].slice(0, 6);
                if (!files.length) return;
                try { await save(); const x = await api.photos(w.id, tool === "key" ? "key" : "questions", files); setTool(null); setW((old) => ({ ...old, reading: x.reading, questions: x.questions })); } catch (x) { setState(why(x, t)); }
              }} />
            </div>
          )}
          {reading && <p className="note" role="status"><span className="spin" aria-hidden />{t("reading_photos")}</p>}
          {(w.reading === "failed" || w.reading === "unreadable") && <p className="note bad">{t("read_failed")}</p>}
          {w.questions.length === 0 && !reading && !whole && <p className="muted">{t("no_questions")}</p>}
          {w.questions.length > 0 && <div className="row wrap between"><Facts items={[[t("l_questions"), w.questions.length], [t("l_marks"), num(total)]]} /><small>{t("ai_check")}</small></div>}
          {missing > 0 && !reading && <div className="row wrap"><Act t={t} kind="btn ghost" run={async () => { const qs = await api.fillAnswers(w.id, latest.current.questions); change({ questions: qs }); }}>{t("fill_answers")} ({missing})</Act></div>}
        </Box>
          {w.questions.length > 0 && <ol className="q-list">{w.questions.map((q, i) => (
            <li key={q.id} className={tried && !ready(q) ? "q bad" : "q"}>
              <QuestionCard ctx={ctx} cls={cls} q={q} n={i + 1} set={(p) => set(i, p)} remove={() => change({ questions: w.questions.filter((_, k) => k !== i) })}
                up={i > 0 ? () => { const qs = [...w.questions]; [qs[i - 1], qs[i]] = [qs[i], qs[i - 1]]; change({ questions: qs }); } : undefined} />
            </li>
          ))}</ol>}
          <Box title={t("files_t")} note={t("files_note")} icon="file" actions={w.files.length < 5 && <label className="btn sm ghost upload">{uploading ? t("uploading") : t("add_file")}<input type="file" className="sr" accept="application/pdf,image/*" disabled={uploading} onChange={async (e) => {
                const input = e.target, files = [...(input.files ?? [])].slice(0, 5 - w.files.length);
                if (!files.length) return;
                setUploading(true);
                setFileNote(null);
                try { for (const f of files) took(await api.addFile(w.id, f)); } catch (x) { setFileNote((x as ApiError).status === 415 ? t("file_kind") : (x as ApiError).status === 413 ? t("file_big") : why(x, t)); }
                setUploading(false);
                input.value = "";
              }} multiple /></label>}>
            {fileNote && <p className="note bad" role="status">{fileNote}</p>}
            {w.files.length > 0 && <ul className="list">{w.files.map((f) => (
              <li key={f.id} className="row between"><a className="btn sm ghost" href={f.url} target="_blank" rel="noreferrer"><bdi>{f.name}</bdi> <small>{size(f.size)}</small></a>
                <Act t={t} kind="btn sm ghost danger" run={async () => took(await api.dropFile(w.id, f.id))}>{t("remove")}</Act></li>
            ))}</ul>}
            {whole && (
              <>
                <p className="note">{t("file_is_work")}</p>
                <div className="fields"><label>{t("file_marks")}<input type="number" min={1} max={500} value={w.file_marks ?? 10} onChange={(e) => change({ file_marks: Math.max(1, Math.min(500, Number(e.target.value) || 1)) })} /></label></div>
                <details><summary>{t("file_topic")}</summary><Topics ctx={ctx} cls={cls} single value={w.file_topic ? [w.file_topic] : []} onChange={(v) => change({ file_topic: v[0] ?? null })} /></details>
              </>
            )}
          </Box>
        </div>
        <Box title={t("l_send_to")} icon="send" className="side">
          <div className="chips">{(["homework", "exam"] as const).map((k) => <button key={k} type="button" className="chip" aria-pressed={w.kind === k} onClick={() => change({ kind: k })}>{t(`kind_${k}`)}</button>)}</div>
          <Who ctx={ctx} cls={cls} value={w.target} onChange={(target) => change({ target })} />
          <label>{t(exam ? "due_at_exam" : "due_at")}<input type="datetime-local" value={toLocal(w.due_at)} onChange={(e) => change({ due_at: toIso(e.target.value) })} /></label>
          <label>{t("starts_at")}<input type="datetime-local" value={toLocal(w.starts_at)} onChange={(e) => change({ starts_at: toIso(e.target.value) })} /></label>
          {exam && <label>{t("minutes_l")}<input type="number" min={5} max={300} value={w.minutes ?? ""} onChange={(e) => change({ minutes: e.target.value ? Math.min(300, Math.max(5, Number(e.target.value))) : null })} /></label>}
          {!exam && cls.lectures.length > 0 && (
            <label>{t("lecture_l")}<select value={w.lecture_id ?? ""} onChange={(e) => change({ lecture_id: e.target.value || null })}>
              <option value="">{t("no_lecture")}</option>
              {[...cls.lectures].reverse().map((l) => <option key={l.id} value={l.id}>{new Date(`${l.lecture_date}T12:00`).toLocaleDateString(lang === "ar" ? "ar-EG-u-nu-latn" : "en-GB", { day: "numeric", month: "short" })} {l.title ?? t(l.type)}</option>)}
            </select></label>
          )}
          <label>{t("note_l")}<textarea rows={2} maxLength={1000} value={w.note} onChange={(e) => change({ note: e.target.value })} /></label>
          <div className="row wrap">
            <Act t={t} disabled={reading || uploading || (w.questions.length === 0 && w.files.length === 0) || !targetReady(w.target)} run={async () => {
              setTried(true);
              if (!latest.current.questions.every(ready)) { setState(t("err_unfinished")); return; }
              if (!confirm(t("send_q"))) return;
              await save();
              sent(await api.sendWork(w.id));
            }}>{t("send")}</Act>
            <Act t={t} kind="btn ghost danger" ask={t("sure_q")} run={async () => { clearTimeout(timer.current); timer.current = 0; await api.deleteWork(w.id); go(`/c/${cls.id}/work`); }}>{t("remove")}</Act>
          </div>
          {state !== "saved" && state !== "saving" && <p role="alert" className="note bad">{state}</p>}
        </Box>
      </div>
    </>
  );
}

const newId = () => Math.random().toString(36).slice(2, 10);

function AskAi({ ctx, cls, w, add }: { ctx: Ctx; cls: ClassData; w: Work; add: (qs: Question[]) => void }) {
  const { api, t } = ctx;
  const [topics, setTopics] = useState<string[]>([]);
  const [counts, setCounts] = useState<Record<Written, number>>({ choice: 4, truefalse: 0, short: 0, long: 2 });
  const [difficulty, setDifficulty] = useState<Level | "mixed">("mixed");
  const [about, setAbout] = useState("");
  const [mistakes, setMistakes] = useState(false);
  const [busy, setBusy] = useState(false);
  const n = TYPES.reduce((s, k) => s + counts[k], 0);
  return (
    <div className="panel">
      <Topics ctx={ctx} cls={cls} value={topics} onChange={setTopics} />
      <fieldset><legend>{t("how_many")}</legend>
        <div className="fields four">{TYPES.map((k) => <label key={k}>{t(`t_${k}`)}<input type="number" min={0} max={18} value={counts[k]} onChange={(e) => setCounts({ ...counts, [k]: Math.max(0, Math.min(18, Number(e.target.value) || 0)) })} /></label>)}</div>
      </fieldset>
      <fieldset><legend>{t("difficulty")}</legend>
        <div className="chips">{(["mixed", "easy", "medium", "hard"] as const).map((d) => <button key={d} type="button" className="chip" aria-pressed={difficulty === d} onClick={() => setDifficulty(d)}>{t(`d_${d}`)}</button>)}</div>
      </fieldset>
      <label>{t("about")}<input maxLength={500} placeholder={t("about_ph")} value={about} onChange={(e) => setAbout(e.target.value)} /></label>
      {cls.members.length > 0 && <label className="tickbox"><input type="checkbox" checked={mistakes} onChange={(e) => setMistakes(e.target.checked)} />{t("use_mistakes")}</label>}
      <div className="row wrap">
        <Act t={t} disabled={n < 1 || n > 18 || (!topics.length && !about.trim())} run={async () => {
          setBusy(true);
          try { add(await api.writeQuestions(cls.id, { kind: w.kind, topics, counts, difficulty, about, use_mistakes: mistakes, avoid: w.questions.map((q) => q.q.slice(0, 160)) })); } finally { setBusy(false); }
        }}>{t("write_now")}</Act>
        {busy && <span className="muted" role="status">{t("writing")}</span>}
      </div>
    </div>
  );
}

function QuestionCard({ ctx, cls, q, n, set, remove, up }: { ctx: Ctx; cls: ClassData; q: Question; n: number; set: (p: Partial<Question>) => void; remove: () => void; up?: () => void }) {
  const { t, api } = ctx;
  const [open, setOpen] = useState(!q.q);
  const units = useTopics(api, cls);
  const topic = units.flatMap((u) => u.topics).find((x) => x.id === q.topic_id);
  if (!open) return (
    <>
      <div className="row between top"><p dir="auto" className="grow"><b>{n}. <MathText text={q.q} /></b></p><Facts items={[[t("marks"), num(q.marks)]]} /></div>
      {q.type === "choice" && <ul className="options">{q.choices.map((c) => <li key={c} dir="auto" className={c === q.answer ? "right" : ""}>{c === q.answer && <span aria-label={t("v_correct")}>✓ </span>}<MathText text={c} /></li>)}</ul>}
      {q.type === "truefalse" && q.answer && <p className="right">✓ {t(`truth_${q.answer}` as Key)}</p>}
      {(q.type === "short" || q.type === "long") && q.answer && <details><summary>{t("right_answer")}</summary><p dir="auto" className="pre"><MathText text={q.answer} /></p>{q.scheme && <p dir="auto" className="pre muted small"><MathText text={q.scheme} /></p>}</details>}
      {!q.answer && <p className="warn small">{t("need_answer")}</p>}
      <div className="row wrap q-foot"><Meta className="grow" items={[t(`t_${q.type}`), t(`d_${q.difficulty}`), topic?.name]} />
        {up && <button className="btn sm ghost" onClick={up}>{t("move_up")}</button>}<button className="btn sm ghost" onClick={() => setOpen(true)}>{t("edit")}</button><button className="btn sm ghost danger" onClick={remove}>{t("remove")}</button></div>
    </>
  );
  const choose = (i: number, v: string) => set({ choices: q.choices.map((c, k) => (k === i ? v : c)), ...(q.choices[i] === q.answer ? { answer: v } : {}) });
  return (
    <div className="q-edit">
      <div className="chips">{TYPES.map((k) => <button key={k} type="button" className="chip" aria-pressed={q.type === k}
        onClick={() => set({ type: k, choices: k === "choice" ? (q.choices.length ? q.choices : ["", ""]) : [], answer: k === "choice" || k === "truefalse" || q.type === "choice" || q.type === "truefalse" ? "" : q.answer })}>{t(`t_${k}`)}</button>)}</div>
      <label>{t("question")} {n}<textarea dir="auto" rows={3} maxLength={1500} value={q.q} onChange={(e) => set({ q: e.target.value })} /></label>
      {q.type === "choice" && <fieldset><legend>{t("choices")}</legend>
        {q.choices.map((c, i) => (
          <div key={i} className="row choice-row">
            <input type="radio" name={`right-${q.id}`} aria-label={`${t("v_correct")} ${i + 1}`} checked={!!c && c === q.answer} disabled={!c} onChange={() => set({ answer: c })} />
            <input dir="auto" aria-label={`${t("choices")} ${i + 1}`} maxLength={300} value={c} onChange={(e) => choose(i, e.target.value)} />
            {q.choices.length > 2 && <button type="button" className="btn sm ghost danger" aria-label={t("remove")} onClick={() => set({ choices: q.choices.filter((_, k) => k !== i), ...(c === q.answer ? { answer: "" } : {}) })}>✕</button>}
          </div>
        ))}
        {q.choices.length < 6 && <button type="button" className="btn sm ghost" onClick={() => set({ choices: [...q.choices, ""] })}>{t("add_choice")}</button>}
      </fieldset>}
      {q.type === "truefalse" && <div className="chips">{(["true", "false"] as const).map((v) => <button key={v} type="button" className="chip" aria-pressed={q.answer === v} onClick={() => set({ answer: v })}>{t(`truth_${v}`)}</button>)}</div>}
      {(q.type === "short" || q.type === "long") && <label>{t("right_answer")}<textarea dir="auto" rows={4} maxLength={3000} value={q.answer} onChange={(e) => set({ answer: e.target.value })} /></label>}
      <label>{t(q.type === "short" || q.type === "long" ? "points" : "solution")}<textarea dir="auto" rows={2} maxLength={1500} placeholder={q.type === "short" || q.type === "long" ? t("points_ph") : ""} value={q.scheme} onChange={(e) => set({ scheme: e.target.value })} /></label>
      <div className="fields">
        <label>{t("marks")}<input type="number" min={0.25} max={100} step={0.25} value={q.marks} onChange={(e) => set({ marks: Math.max(0.25, Number(e.target.value) || 1) })} /></label>
        <label>{t("topic")}<select value={q.topic_id ?? ""} onChange={(e) => set({ topic_id: e.target.value || null })}><option value="">{t("no_topic")}</option>{units.map((u) => <optgroup key={u.id} label={u.name}>{u.topics.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}</optgroup>)}</select></label>
      </div>
      {/[\^_√∫`²³]/.test(q.q) && <p dir="auto" className="note"><small>{t("preview")}</small><MathText text={q.q} /></p>}
      <button type="button" className="btn ghost" disabled={!q.q.trim()} onClick={() => { if (q.type === "choice") set({ choices: q.choices.filter((c) => c.trim()) }); setOpen(false); }}>{t("close")}</button>
    </div>
  );
}

// ---------------------------------------------------------------- after sending
function Sent({ ctx, cls, w, student, changed }: { ctx: Ctx; cls: ClassData; w: Work; student?: string; changed: (w: Work) => void }) {
  const { api, t, lang } = ctx;
  const { value: r, error, reload } = useLoad(() => api.results(w.id), [api, w.id]);
  const [note, setNote] = useState<string | null>(null);
  const [due, setDue] = useState<string | null>(null);
  const waiting = r?.students.some((s) => s.status === "submitted" && !s.waiting);
  useEffect(() => { // the AI is suggesting marks right now
    if (!waiting) return;
    const poll = setInterval(reload, 6000);
    return () => clearInterval(poll);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [waiting]);
  const queue = r?.students.filter((s) => ["checked", "submitted"].includes(s.status)) ?? [];
  const open = (uid: string | null) => go(uid ? `/w/${w.id}/${encodeURIComponent(uid)}` : `/w/${w.id}`);
  return (
    <>
      <Band back={{ href: `#/c/${w.class_id}/work`, text: cls.name }} title={<bdi>{w.title}</bdi>}
        sub={<Facts items={[[t("l_type"), t(`kind_${w.kind}`)], w.count > 0 && [t("l_questions"), w.count], [t("l_marks"), num(w.total)], [t("l_due"), w.due_at ? when(w.due_at, lang) : t("l_empty_date")], !!r && [t("l_handed"), <bdi dir="ltr">{r.students.filter((s) => !["none", "open"].includes(s.status)).length}/{r.students.length}</bdi>]]} />}>
        {due === null && <button className="btn ghost sm" onClick={() => setDue(toLocal(w.due_at))}>{t("edit")} {t(w.kind === "exam" ? "due_at_exam" : "due_at")}</button>}
      </Band>
      <div className="stack">
      {due !== null && <Box title={t(w.kind === "exam" ? "due_at_exam" : "due_at")} icon="period">
        <form className="inline" onSubmit={(e) => e.preventDefault()}><input type="datetime-local" aria-label={t("due_at")} value={due} onChange={(e) => setDue(e.target.value)} />
          <Act t={t} kind="btn" run={async () => { changed(await api.saveWork(w.id, { due_at: toIso(due) })); setDue(null); }}>{t("save")}</Act><button type="button" className="link" onClick={() => setDue(null)}>{t("cancel")}</button></form>
      </Box>}
      {w.files.length > 0 && <Box title={t("files_t")} icon="file"><p className="row wrap">{w.files.map((f) => <a key={f.id} className="btn sm ghost" href={f.url} target="_blank" rel="noreferrer"><bdi>{f.name}</bdi></a>)}</p></Box>}
      {error ? <ErrorBox t={t} error={error} retry={reload} /> : !r ? <Loading t={t} /> : student && r.students.some((s) => s.student === student) ? (
        <AnswerSheet key={student} ctx={ctx} w={w} uid={student} done={reload} close={() => open(null)} next={queue.find((s) => s.student !== student)?.student} go={open} />
      ) : (
        <div className="cols">
          <Box title={t("results_t")} icon="students" flush actions={queue.length > 0 && w.count > 0 && <Act t={t} kind="btn sm" ask={t("approve_all_q")} run={async () => { const x = await api.approveAll(w.id); setNote(t("approved_n", { a: x.returned, b: x.left })); await reload(); }}>{t("approve_all")}</Act>}>
            {note && <p className="note" role="status">{note}</p>}
            <ul className="lines two-facts">{[...r.students].sort((a, b) => RANK[a.status] - RANK[b.status]).map((s) => (
              <Line key={s.student} icon="students" face={s.name} name={s.name} href={["none", "open"].includes(s.status) ? undefined : `#/w/${w.id}/${encodeURIComponent(s.student)}`}
                facts={[[t("l_status"), t(`s_${s.status}`)], [t("l_marks"), s.marks == null ? "—" : <bdi className="num" dir="ltr">{num(s.marks)}/{num(w.total)}</bdi>]]}
                end={<>{s.late && <span className="tag st-weak">{t("late")}</span>}{s.unsure > 0 && <span className="tag">{t("unsure_n", { n: s.unsure })}</span>}</>} />
            ))}</ul>
          </Box>
          {w.count > 0 && <Box title={t("per_question")} icon="overview" flush><PerQuestion ctx={ctx} w={w} r={r} /></Box>}
        </div>
      )}
      <p><Act t={t} kind="btn sm ghost danger" ask={t("delete_work_q")} run={async () => { await api.deleteWork(w.id); go(`/c/${cls.id}/work`); }}>{t("remove")}</Act></p>
      </div>
    </>
  );
}
const RANK = { checked: 0, submitted: 1, returned: 2, open: 3, none: 4 };

function PerQuestion({ ctx: { t }, w, r }: { ctx: Ctx; w: Work; r: Results }) {
  const stats = new Map(r.questions.map((x) => [x.id, x]));
  return (
    <ol className="list plain-list">{w.questions.map((q, i) => {
      const s = stats.get(q.id);
      return (
        <li key={q.id}>
          <p dir="auto"><b>{i + 1}. <MathText text={q.q} /></b></p>
          {s && s.average != null && <div className="row meter-row"><Meter rate value={s.average} label={`${t("question")} ${i + 1}`} /><span className="num">{pct(s.average)}</span></div>}
          {s && s.answers > 0 && <Meta items={[t("answered_full", { a: s.full, b: s.answers }), s.mistake && s.mistake !== "other" && t("most_mistake", { m: t(`mis_${s.mistake}` as Key) })]} />}
          <details><summary>{t("right_answer")}</summary><p dir="auto" className="pre"><MathText text={q.type === "truefalse" ? t(`truth_${q.answer}` as Key) : q.answer} /></p></details>
        </li>
      );
    })}</ol>
  );
}

function AnswerSheet({ ctx, w, uid, done, close, next, go: open }: { ctx: Ctx; w: Work; uid: string; done: () => Promise<unknown>; close: () => void; next?: string; go: (uid: string) => void }) {
  const { api, t } = ctx;
  const { value: s, error, reload } = useLoad(() => api.sheet(w.id, uid), [api, w.id, uid]);
  const [marks, setMarks] = useState<Record<string, { marks: string; feedback: string }>>({});
  const [comment, setComment] = useState("");
  const [photos, setPhotos] = useState<string[]>([]);
  const [note, setNote] = useState<{ text: string; bad?: boolean } | null>(null);
  useEffect(() => {
    if (!s) return;
    setMarks(Object.fromEntries(s.questions.map((q) => [q.id, { marks: q.got == null ? "" : String(q.got), feedback: q.feedback.replace(/`/g, "") }])));
    setComment(s.comment);
  }, [s]);
  const count = s?.photos ?? 0;
  useEffect(() => {
    const urls: string[] = [];
    let off = false;
    (async () => { for (let i = 0; i < count && !off; i++) { const u = URL.createObjectURL(await api.sheetPhoto(w.id, uid, i)); urls.push(u); if (!off) setPhotos([...urls]); } })().catch(() => {});
    return () => { off = true; urls.forEach((u) => URL.revokeObjectURL(u)); };
  }, [api, count, uid, w.id]);
  if (error) return <ErrorBox t={t} error={error} retry={reload} />;
  if (!s) return <Loading t={t} />;
  const valid = s.questions.every((q) => { const v = marks[q.id]?.marks; return v !== undefined && v.trim() !== "" && Number(v) >= 0 && Number(v) <= q.marks; });
  const total = s.questions.reduce((n, q) => n + (Number(marks[q.id]?.marks) || 0), 0);
  const feedback = (q: Sheet["questions"][number]) => { const v = marks[q.id]?.feedback ?? ""; return v === q.feedback.replace(/`/g, "") ? q.feedback : v; }; // untouched: keep its formulas
  return (
    <div className="stack">
      <Box title={<bdi>{s.name}</bdi>} icon="students" actions={<button className="btn sm ghost" onClick={close}>{t("close_sheet")}</button>}>
        <Facts items={[[t("l_status"), t(`s_${s.status}`)], [t("l_marks"), <bdi className="num total" dir="ltr">{num(total)}/{num(w.total)}</bdi>], s.late && [t("due_at"), <span className="warn">{t("late")}</span>]]} />
      {s.waiting && <p className="note">{t("waiting_ai")}</p>}
      {photos.length > 0 && <div className="photos">{photos.map((src, i) => <a key={src} href={src} target="_blank" rel="noreferrer"><img src={src} alt={`${t("photo")} ${i + 1}`} /></a>)}</div>}
      </Box>
      <ol className="q-list">{s.questions.map((q, i) => (
        <li key={q.id} className={q.sure === false && s.status === "checked" ? "q look" : "q"}>
          <div className="row between top"><p dir="auto" className="grow"><b>{i + 1}. <MathText text={q.q} /></b></p>
            <span className="mark" dir="ltr"><input inputMode="decimal" aria-label={`${t("marks")} ${i + 1}`} value={marks[q.id]?.marks ?? ""} onChange={(e) => { setNote(null); setMarks({ ...marks, [q.id]: { ...marks[q.id], marks: e.target.value } }); }} />/{num(q.marks)}</span></div>
          {q.type === "file" ? q.said && <p dir="auto" className="pre">{q.said}</p> : <div className="compare">
            <div><small>{t("his_answer_is")}</small><p dir="auto" className="pre">{q.said ? <MathText text={q.type === "truefalse" ? t(`truth_${q.said}` as Key) : q.said} /> : <span className="muted">{t("blank")}</span>}</p></div>
            <div><small>{t("your_answer")}</small><p dir="auto" className="pre"><MathText text={q.type === "truefalse" ? t(`truth_${q.answer}` as Key) : q.answer} /></p>{(q.type === "short" || q.type === "long") && q.scheme && <small dir="auto"><MathText text={q.scheme} /></small>}</div>
          </div>}
          {s.status === "checked" && q.sure === false && q.type !== "file" && <p className="warn small">{t("check_this")}</p>}
          {(q.type === "short" || q.type === "long" || q.type === "file" || marks[q.id]?.feedback) && <label className="small">{t("feedback_l")}<textarea dir="auto" rows={2} maxLength={800} value={marks[q.id]?.feedback ?? ""} onChange={(e) => setMarks({ ...marks, [q.id]: { ...marks[q.id], feedback: e.target.value } })} /></label>}
        </li>
      ))}</ol>
      <Box title={t("return_it")} icon="send">
      <label>{t("comment_l")}<textarea dir="auto" rows={2} maxLength={800} value={comment} onChange={(e) => setComment(e.target.value)} /></label>
      {s.status === "checked" && <p className="muted small">{t(s.questions[0]?.type === "file" ? "file_mark_it" : "suggested")}</p>}
      {note && <p className={note.bad ? "note bad" : "note"} role="status">{note.text}</p>}
      <div className="row wrap">
        <Act t={t} run={async () => {
          if (!valid) { setNote({ text: t("fill_marks"), bad: true }); return; }
          await api.approve(w.id, uid, { marks: Object.fromEntries(s.questions.map((q) => [q.id, { marks: Number(marks[q.id].marks), feedback: feedback(q), mistake: q.mistake }])), comment });
          setNote({ text: t("returned_ok") });
          await Promise.all([reload(), done()]);
        }}>{t(s.status === "returned" ? "return_again" : "return_it")}</Act>
        {next && <button className="btn ghost" onClick={() => open(next)}>{t("next_student")}</button>}
        {s.status !== "returned" && <Act t={t} kind="link" ask={t("reopen_q")} run={async () => { await api.reopen(w.id, uid); await done(); close(); }}>{t("reopen")}</Act>}
      </div>
      </Box>
    </div>
  );
}
