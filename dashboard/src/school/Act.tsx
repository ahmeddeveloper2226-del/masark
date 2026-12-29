import { useEffect, useState } from "react";
import { type Key } from "../i18n";
import { ErrorBox, Loading } from "../ui";
import { Act as Button, Empty, pct, toIso, toLocal, useLoad, when, why } from "../teacher/parts";
import { GradeSelect } from "../teacher/Home";
import type { Draft, SessionType, Staff } from "./api";
import { sgo, type SCtx } from "./School";
import { Dimensions, Rubric } from "./Training";

/** What the forms choose from: the subjects and classes this person may use, and the school's teachers. */
function useChoices(ctx: SCtx) {
  const { value: staff } = useLoad(ctx.api.staff, [ctx.api]);
  const { value: catalog } = useLoad(ctx.api.catalog, [ctx.api]);
  const classes = (staff?.staff ?? []).flatMap((p) => p.classes.map((c) => ({ ...c, teacher: p.name })));
  const allowed = ctx.me.can_see;
  const subjects = (catalog ?? []).filter((c) => allowed === null || allowed.includes(c.subject_slug));
  const name = (slug: string) => { const s = catalog?.find((x) => x.subject_slug === slug); return s ? (ctx.lang === "ar" ? s.name_ar : s.name_en) : slug; };
  return { staff: staff as Staff | null, classes, subjects, name };
}

/** The year whose book the lessons come from: that of the chosen lesson, else that of the classes, until somebody picks another one. */
function useYear(topic: string, classes: { subject_slug: string; grade: string }[], subject: string): [string, (v: string) => void] {
  const [own, setOwn] = useState("");
  const m = /^\w+\.([ps])([123])[0-9a-f]{5}\./.exec(topic);
  const ofTopic = m ? `${m[1] === "p" ? "prep" : "secondary"}:year_${m[2]}` : "";
  return [own || ofTopic || classes.find((c) => c.subject_slug === subject)?.grade || "secondary:year_3", setOwn];
}

function TopicSelect({ ctx, subject, grade, value, onChange, optional }: { ctx: SCtx; subject: string; grade: string; value: string; onChange: (v: string) => void; optional?: boolean }) {
  const { value: units } = useLoad(() => (subject ? ctx.api.topics(subject, grade) : Promise.resolve([])), [ctx.api, subject, grade]);
  return (
    <label>{ctx.t("sc_topic")}
      <select value={value} onChange={(e) => onChange(e.target.value)} disabled={!subject}>
        <option value="">{optional ? "—" : ctx.t("sc_choose")}</option>
        {(units ?? []).map((u) => <optgroup key={u.id} label={u.name}>{u.topics.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}</optgroup>)}
      </select>
    </label>
  );
}

/** In the administrator's own words: the AI fills in the form, a person sends it. */
function Say({ ctx, use }: { ctx: SCtx; use: (d: Draft) => void }) {
  const { api, t } = ctx;
  const [text, setText] = useState("");
  const [unclear, setUnclear] = useState("");
  return (
    <div className="panel">
      <label>{t("sc_say")}<textarea dir="auto" rows={3} maxLength={1500} placeholder={t("sc_say_ph")} value={text} onChange={(e) => setText(e.target.value)} /></label>
      <p className="muted small">{t("sc_say_note")}</p>
      {unclear && <p className="note bad" role="status">{t("sc_unclear", { m: unclear })}</p>}
      <div><Button t={t} disabled={text.trim().length < 5} run={async () => { const d = await api.draft(text.trim()); setUnclear(d.unclear); use(d); }}>{t("sc_say_go")}</Button></div>
    </div>
  );
}

// ----------------------------------------------------------------------------- AI sessions for students
export function Actions({ ctx, id, extra }: { ctx: SCtx; id?: string; extra?: string }) {
  const { api, t, lang } = ctx;
  const { value: list, error, reload } = useLoad(api.actions, [api, id]);
  if (id === "new") return <NewAction key={extra} ctx={ctx} start={extra} />;
  if (id) return <ActionReportPage ctx={ctx} id={id} />;
  return (
    <>
      <h2>{t("sc_actions")}</h2>
      <p className="muted">{t("sc_actions_note")}</p>
      <a className="btn" href="#/school/act/new">{t("sc_new_action")}</a>
      {error ? <ErrorBox t={t} error={error} retry={reload} /> : !list ? <Loading t={t} /> : list.length === 0 ? <Empty title={t("sc_no_actions")} text={t("sc_no_actions_text")} /> : (
        <ul className="people">{list.map((a) => (
          <li key={a.id}><a href={`#/school/act/${a.id}`}>
            <span className="grow"><b><bdi>{a.title}</bdi></b>
              <small>{[a.subject_name, a.topic_name, t(`ty_${a.type}` as Key), t(`sc_state_${a.state}` as Key, { d: when(a.starts_at, lang) }), t("sc_done_of", { a: a.done, b: a.students })].join(" · ")}</small></span>
            <span className="chev" aria-hidden /></a></li>
        ))}</ul>
      )}
    </>
  );
}

function NewAction({ ctx, start }: { ctx: SCtx; start?: string }) {
  const { api, t } = ctx;
  const { classes, subjects, name, staff } = useChoices(ctx);
  const [first, firstTopic] = (start ?? "").split(":");
  const [f, set] = useState({ title: "", subject_slug: first ?? "", topic_id: firstTopic ?? "", type: "practice" as SessionType, objective: "",
    mode: "classes" as "classes" | "weak", classes: [] as string[], starts: "", due: "", from_text: "" });
  const [teachers, setTeachers] = useState<string[] | null>(null); // the AI understood: a training for teachers
  const [grade, setGrade] = useYear(f.topic_id, classes, f.subject_slug);
  const mine = classes.filter((c) => c.subject_slug === f.subject_slug);
  useEffect(() => { if (staff && !f.classes.length && f.subject_slug) set((x) => ({ ...x, classes: classes.filter((c) => c.subject_slug === x.subject_slug).map((c) => c.id) })); },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [staff, f.subject_slug]);
  const use = (d: Draft) => {
    set({ title: d.title, subject_slug: d.subject_slug ?? "", topic_id: d.topic_id ?? "", type: d.type, objective: d.objective, mode: d.mode, classes: d.classes,
      starts: toLocal(d.starts_at), due: toLocal(d.due_at), from_text: d.from_text });
    setTeachers(d.audience === "teachers" ? d.teachers : null);
  };
  if (teachers) return <NewTraining ctx={ctx} draft={{ subject: f.subject_slug, topic: f.topic_id, objective: f.objective, teachers, title: f.title, from_text: f.from_text, due: f.due, starts: f.starts }} />;
  return (
    <>
      <a className="link tight" href="#/school/act">{t("sc_back")}</a>
      <h2>{t("sc_new_action")}</h2>
      <Say ctx={ctx} use={use} />
      <form className="panel" onSubmit={(e) => e.preventDefault()}>
        <label>{t("sc_title_l")}<input dir="auto" maxLength={120} value={f.title} onChange={(e) => set({ ...f, title: e.target.value })} /></label>
        <div className="fields">
          <label>{t("sc_subject")}<select value={f.subject_slug} onChange={(e) => set({ ...f, subject_slug: e.target.value, topic_id: "", classes: [] })}>
            <option value="">{t("sc_choose")}</option>{subjects.map((s) => <option key={s.subject_slug} value={s.subject_slug}>{name(s.subject_slug)}</option>)}</select></label>
          <label>{t("grade")}<GradeSelect value={grade} onChange={(g) => { setGrade(g); set({ ...f, topic_id: "" }); }} lang={ctx.lang} t={t} /></label>
          <TopicSelect ctx={ctx} subject={f.subject_slug} grade={grade} value={f.topic_id} onChange={(v) => set({ ...f, topic_id: v })} />
        </div>
        <div className="choices three">{(["explain", "practice", "test"] as const).map((k) => (
          <label key={k} className="choice"><input type="radio" name="type" checked={f.type === k} onChange={() => set({ ...f, type: k })} /><span><b>{t(`ty_${k}`)}</b><small>{t(`ty_${k}_n`)}</small></span></label>
        ))}</div>
        <label>{t("objective")}<input dir="auto" maxLength={300} placeholder={t("objective_ph")} value={f.objective} onChange={(e) => set({ ...f, objective: e.target.value })} /></label>
        <fieldset><legend>{t("sc_for")}</legend>
          <div className="chips">{(["classes", "weak"] as const).map((k) => <button key={k} type="button" className="chip" aria-pressed={f.mode === k} onClick={() => set({ ...f, mode: k })}>{t(`sc_mode_${k}`)}</button>)}</div>
          <div className="chips" role="group" aria-label={t("sc_pick_classes")}>{mine.map((c) => {
            const on = f.classes.includes(c.id);
            return <button key={c.id} type="button" className="chip" aria-pressed={on} onClick={() => set({ ...f, classes: on ? f.classes.filter((x) => x !== c.id) : [...f.classes, c.id] })}>{c.name} · {c.teacher}</button>;
          })}</div>
          {f.subject_slug && mine.length === 0 && <p className="muted small">{t("sc_no_classes")}</p>}
        </fieldset>
        <div className="fields">
          <label>{t("starts_at")}<input type="datetime-local" value={f.starts} onChange={(e) => set({ ...f, starts: e.target.value })} /></label>
          <label>{t("due_at")}<input type="datetime-local" value={f.due} onChange={(e) => set({ ...f, due: e.target.value })} /></label>
        </div>
        <div><Button t={t} disabled={!f.topic_id || !f.classes.length} run={async () => {
          const a = await api.act({ title: f.title, subject_slug: f.subject_slug, topic_id: f.topic_id, type: f.type, objective: f.objective, mode: f.mode, classes: f.classes,
            starts_at: toIso(f.starts), due_at: toIso(f.due), from_text: f.from_text });
          sgo(`/school/act/${a.id}`);
        }}>{t("sc_start")}</Button></div>
      </form>
    </>
  );
}

function ActionReportPage({ ctx, id }: { ctx: SCtx; id: string }) {
  const { api, t, lang } = ctx;
  const { value: r, error, reload } = useLoad(() => api.action(id), [api, id]);
  if (error) return <ErrorBox t={t} error={error} retry={reload} />;
  if (!r) return <Loading t={t} />;
  const s = r.summary;
  return (
    <>
      <a className="link tight" href="#/school/act">{t("sc_back")}</a>
      <h2><bdi>{r.title}</bdi></h2>
      <p className="muted">{[r.subject_name, r.topic_name, t(`ty_${r.type}` as Key), t(`sc_state_${r.state}` as Key, { d: when(r.starts_at, lang) }), r.objective].filter(Boolean).join(" · ")}</p>
      <dl className="tiles">
        <div><dt>{t("sc_took_part")}</dt><dd>{s.started}/{s.students}</dd></div>
        <div><dt>{t("sc_finished")}</dt><dd>{s.done}</dd></div>
        <div><dt>{t("sc_score")}</dt><dd>{pct(s.average)}</dd></div>
        <div><dt>{t("sc_moved")}</dt><dd>{t("sc_moved_n", { a: s.improved, b: s.compared })}</dd><small>{pct(s.before)} → {pct(s.after)} → {pct(s.now)}</small></div>
      </dl>
      {s.still_weak > 0 && <p className="note">{t("sc_still_weak", { n: s.still_weak })}</p>}
      {s.mistakes.length > 0 && <p className="muted">{s.mistakes.map((m) => `${t(`mis_${m.mistake}` as Key)} (${m.count})`).join(" · ")}</p>}
      <h3>{t("sc_per_class")}</h3>
      <div className="table-wrap"><table>
        <thead><tr><th>{t("sc_class_page")}</th><th>{t("sc_took_part")}</th><th>{t("sc_finished")}</th><th>{t("sc_score")}</th><th>{t("sc_moved")}</th></tr></thead>
        <tbody>{r.per_class.map((c) => <tr key={c.id}><th scope="row"><bdi>{c.name}</bdi><small><bdi>{c.teacher}</bdi></small></th><td className="num">{c.started}/{c.students}</td><td className="num">{c.done}</td><td className="num">{pct(c.average)}</td><td className="num">{c.improved}/{c.compared}</td></tr>)}</tbody>
      </table></div>
      <h3>{t("sc_per_student")}</h3>
      <div className="table-wrap"><table>
        <thead><tr><th>{t("sc_students")}</th><th>{t("sc_class_page")}</th><th>{t("sc_score")}</th><th>{t("sc_level_then")}</th></tr></thead>
        <tbody>{r.rows.map((x) => <tr key={x.student + x.class}><th scope="row"><bdi>{x.name}</bdi><small>{t(`sc_status_${x.status}` as Key)}</small></th><td><bdi>{x.class}</bdi></td><td className="num">{pct(x.score)}</td>
          <td className="num" dir="ltr">{pct(x.before)} → {pct(x.after)} → {pct(x.now)}</td></tr>)}</tbody>
      </table></div>
      {r.state !== "cancelled" && <p className="foot"><Button t={t} kind="link danger" ask={t("sc_cancel_q")} run={async () => { await api.cancelAction(id); await reload(); }}>{t("sc_cancel_action")}</Button></p>}
    </>
  );
}

// ----------------------------------------------------------------------------- AI training for teachers
export function Trainings({ ctx, id, extra }: { ctx: SCtx; id?: string; extra?: string }) {
  const { api, t, lang } = ctx;
  const { value: list, error, reload } = useLoad(api.trainings, [api, id]);
  const { value: needs } = useLoad(api.needs, [api]);
  if (id === "new") {
    const [subject, topic, who] = (extra ?? "").split(":");
    return <NewTraining key={extra} ctx={ctx} draft={{ subject: subject ?? "", topic: topic ?? "", teachers: who ? [who] : [] }} />;
  }
  if (id) return <TrainingReportPage ctx={ctx} id={id} />;
  return (
    <>
      <h2>{t("sc_trainings")}</h2>
      <p className="muted">{t("sc_trainings_note")}</p>
      <a className="btn" href="#/school/train/new">{t("sc_new_training")}</a>
      {needs && (
        <section>
          <h3>{t("sc_needs")}</h3>
          <p className="muted small">{t("sc_needs_note", { n: needs.days })}</p>
          {needs.suggestions.length === 0 ? <p className="muted">{t("sc_needs_none")}</p> : (
            <ul className="list">{needs.suggestions.map((n) => (
              <li key={n.uid + n.topic_id} className="row between wrap">
                <span><b><bdi>{n.name}</bdi></b> · {n.subject} · {n.topic}<small>{t("sc_need_row", { a: pct(n.theirs), b: pct(n.others), n: n.students })}</small></span>
                <a className="link tight" href={`#/school/train/new/${n.subject_slug}:${n.topic_id}:${n.uid}`}>{t("sc_train_on")}</a>
              </li>
            ))}</ul>
          )}
        </section>
      )}
      {error ? <ErrorBox t={t} error={error} retry={reload} /> : !list ? <Loading t={t} /> : list.length === 0 ? <p className="muted">{t("sc_no_trainings")}</p> : (
        <ul className="people">{list.map((x) => (
          <li key={x.id}><a href={`#/school/train/${x.id}`}>
            <span className="grow"><b><bdi>{x.title || x.topic}</bdi></b>
              <small>{[x.subject_name, x.topic, t(`sc_state_${x.state}` as Key, { d: when(x.starts_at, lang) }), t("sc_done_of", { a: x.done, b: x.teachers })].join(" · ")}</small></span>
            <span className="chev" aria-hidden /></a></li>
        ))}</ul>
      )}
    </>
  );
}

const MOST_LESSONS = 12;
/** Several lessons of the book, or whole units of it. */
function LessonPicker({ ctx, subject, grade, value, onChange }: { ctx: SCtx; subject: string; grade: string; value: string[]; onChange: (v: string[]) => void }) {
  const { api, t } = ctx;
  const { value: units, error, reload } = useLoad(() => api.topics(subject, grade), [api, subject, grade]);
  if (error) return <ErrorBox t={t} error={error} retry={reload} />;
  if (!units) return <Loading t={t} />;
  const order = units.flatMap((u) => u.topics.map((x) => x.id));
  const put = (list: string[]) => onChange(order.filter((x) => list.includes(x)).slice(0, MOST_LESSONS));
  return (
    <fieldset className="lessons"><legend>{t("tr_lessons")} · {t("tr_lessons_n", { n: value.length })}</legend>
      {units.map((u) => {
        const ids = u.topics.map((x) => x.id), all = ids.every((x) => value.includes(x));
        return (
          <details key={u.id} open={ids.some((x) => value.includes(x)) || undefined}>
            <summary>{u.name}{ids.some((x) => value.includes(x)) && ` · ${ids.filter((x) => value.includes(x)).length}/${ids.length}`}</summary>
            <div className="chips">
              {ids.length > 1 && <button type="button" className="chip" aria-pressed={all} disabled={!all && value.length >= MOST_LESSONS} onClick={() => put(all ? value.filter((x) => !ids.includes(x)) : [...value, ...ids])}><b>{t("tr_all_unit")}</b></button>}
              {u.topics.map((x) => { const on = value.includes(x.id); return <button key={x.id} type="button" className="chip" aria-pressed={on} disabled={!on && value.length >= MOST_LESSONS} onClick={() => put(on ? value.filter((y) => y !== x.id) : [...value, x.id])}>{x.name}</button>; })}
            </div>
          </details>
        );
      })}
    </fieldset>
  );
}

function NewTraining({ ctx, draft }: { ctx: SCtx; draft: { subject: string; topic: string; teachers: string[]; objective?: string; title?: string; from_text?: string; starts?: string; due?: string } }) {
  const { api, t } = ctx;
  const { staff, classes, subjects, name } = useChoices(ctx);
  const [f, set] = useState({ path: "skill" as "skill" | "learn", topics: draft.topic ? [draft.topic] : [], title: draft.title ?? "", subject_slug: draft.subject, topic_id: draft.topic, focus: "", objective: draft.objective ?? "",
    teachers: draft.teachers, starts: draft.starts ?? "", due: draft.due ?? "", from_text: draft.from_text ?? "" });
  const [note, setNote] = useState<string | null>(null);
  const people = (staff?.staff ?? []);
  const [grade, setGrade] = useYear(f.topics[0] ?? f.topic_id, classes, f.subject_slug);
  return (
    <>
      <a className="link tight" href="#/school/train">{t("sc_back")}</a>
      <h2>{t("sc_new_training")}</h2>
      <form className="panel" onSubmit={(e) => e.preventDefault()}>
        <fieldset><legend>{t("tr_path")}</legend><div className="choices">{(["skill", "learn"] as const).map((k) => (
          <label key={k} className="choice"><input type="radio" name="path" checked={f.path === k} onChange={() => set({ ...f, path: k })} /><span><b>{t(`tr_path_${k}`)}</b><small>{t(`tr_path_${k}_note`)}</small></span></label>
        ))}</div></fieldset>
        <label>{t("sc_title_l")}<input dir="auto" maxLength={120} value={f.title} onChange={(e) => set({ ...f, title: e.target.value })} /></label>
        <div className="fields">
          <label>{t("sc_subject")}<select value={f.subject_slug} onChange={(e) => set({ ...f, subject_slug: e.target.value, topic_id: "", topics: [] })}>
            <option value="">{t("sc_choose")}</option>{subjects.map((s) => <option key={s.subject_slug} value={s.subject_slug}>{name(s.subject_slug)}</option>)}</select></label>
          <label>{t("grade")}<GradeSelect value={grade} onChange={(g) => { setGrade(g); set({ ...f, topic_id: "", topics: [] }); }} lang={ctx.lang} t={t} /></label>
          {f.path === "skill" && <TopicSelect ctx={ctx} subject={f.subject_slug} grade={grade} value={f.topic_id} onChange={(v) => set({ ...f, topic_id: v })} optional />}
        </div>
        {f.path === "learn" && f.subject_slug && <LessonPicker ctx={ctx} subject={f.subject_slug} grade={grade} value={f.topics} onChange={(v) => set({ ...f, topics: v })} />}
        {f.path === "skill" && !f.topic_id && <label>{t("sc_focus")}<input dir="auto" maxLength={200} placeholder={t("sc_focus_ph")} value={f.focus} onChange={(e) => set({ ...f, focus: e.target.value })} /></label>}
        <label>{t("objective")}<input dir="auto" maxLength={300} value={f.objective} onChange={(e) => set({ ...f, objective: e.target.value })} /></label>
        <fieldset><legend>{t("sc_who_teachers")}</legend>
          <div className="chips">{people.map((p) => {
            const on = f.teachers.includes(p.uid);
            return <button key={p.uid} type="button" className="chip" aria-pressed={on} onClick={() => set({ ...f, teachers: on ? f.teachers.filter((x) => x !== p.uid) : [...f.teachers, p.uid] })}><bdi>{p.name}</bdi></button>;
          })}</div>
        </fieldset>
        <div className="fields">
          <label>{t("starts_at")}<input type="datetime-local" value={f.starts} onChange={(e) => set({ ...f, starts: e.target.value })} /></label>
          <label>{t("due_at")}<input type="datetime-local" value={f.due} onChange={(e) => set({ ...f, due: e.target.value })} /></label>
        </div>
        {note && <p className="note bad" role="status">{note}</p>}
        <div><Button t={t} disabled={!f.subject_slug || (f.path === "learn" ? !f.topics.length : !f.topic_id && !f.focus.trim()) || !f.teachers.length} run={async () => {
          try {
            const x = await api.train({ title: f.title, subject_slug: f.subject_slug, path: f.path, objective: f.objective, teachers: f.teachers,
              ...(f.path === "learn" ? { topics: f.topics } : { topic_id: f.topic_id || null, focus: f.focus }),
              starts_at: toIso(f.starts), due_at: toIso(f.due), from_text: f.from_text });
            sgo(`/school/train/${x.id}`);
          } catch (x) { setNote(why(x, t)); }
        }}>{t("sc_start")}</Button></div>
      </form>
    </>
  );
}

function TrainingReportPage({ ctx, id }: { ctx: SCtx; id: string }) {
  const { api, t, lang } = ctx;
  const { value: r, error, reload } = useLoad(() => api.training(id), [api, id]);
  if (error) return <ErrorBox t={t} error={error} retry={reload} />;
  if (!r) return <Loading t={t} />;
  const s = r.summary;
  return (
    <>
      <a className="link tight" href="#/school/train">{t("sc_back")}</a>
      <h2><bdi>{r.title || r.topic}</bdi></h2>
      <p className="muted">{[r.subject_name, r.topic, t(`sc_state_${r.state}` as Key, { d: when(r.starts_at, lang) }), r.objective].filter(Boolean).join(" · ")}</p>
      <dl className="tiles">
        <div><dt>{t("sc_took_part")}</dt><dd>{s.started}/{s.teachers}</dd></div>
        <div><dt>{t("sc_finished")}</dt><dd>{s.done}</dd></div>
        <div><dt>{t("sc_t_score")}</dt><dd>{pct(s.average)}</dd></div>
        <div><dt>{t("sc_students_then")}</dt><dd>{t("sc_moved_n", { a: s.improved, b: s.compared })}</dd></div>
      </dl>
      <ul className="list">{r.rows.map((x) => (
        <li key={x.uid}>
          <div className="row between wrap"><b><bdi>{x.name}</bdi></b><span>{t(`sc_status_${x.status}` as Key)} · {pct(x.score)} · {t("sc_t_asked", { n: x.asked })}</span></div>
          <small dir="ltr">{t("sc_students_then")}: {pct(x.students_before)} → {pct(x.students_after)}</small>
          {x.stage && x.status !== "done" && <p className="row between"><span className="small">{t("tr_stage_now", { s: t(`st_${x.stage}` as Key) })}</span><span className="meter"><i style={{ inlineSize: pct(x.step / x.steps) }} /></span></p>}
          {x.first && <details><summary>{x.last ? t("tr_from_to", { a: pct(x.first.score), b: pct(x.last.score) }) : `${t("st_baseline")} · ${pct(x.first.score)}`}</summary><Rubric t={t} now={x.last ?? x.first} before={x.last ? x.first : null} /></details>}
          {x.lessons && x.lessons.length > 0 && <details open={x.status === "done"}><summary>{x.result ? t(x.result.approved ? "tr_approved" : "tr_not_yet") : t("tr_per_lesson")}</summary>
            {x.result && <Dimensions t={t} d={x.result} />}
            <ul className="list">{x.lessons.map((l, i) => <li key={i}><b><bdi>{l.name}</bdi></b><p className="small">{[l.test !== null && `${t("st_test")} ${pct(l.test)} (${t("tr_tries", { n: l.tries })})`, l.design !== null && `${t("st_design")} ${pct(l.design)}`,
              l.teaching !== null && `${t("d_teaching")} ${pct(l.teaching)}`, l.engagement !== null && `${t("d_engagement")} ${pct(l.engagement)}`].filter(Boolean).join(" · ") || "—"}</p></li>)}</ul></details>}
        </li>
      ))}</ul>
      <p className="foot"><Button t={t} kind="link danger" ask={t("sc_delete_training_q")} run={async () => { await api.deleteTraining(id); sgo("/school/train"); }}>{t("remove")}</Button></p>
    </>
  );
}
