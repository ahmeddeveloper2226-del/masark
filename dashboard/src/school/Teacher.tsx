import { useState } from "react";
import type { Key, Lang, T } from "../i18n";
import MathText from "../MathText";
import { ErrorBox, Loading } from "../ui";
import { Act, pct, useLoad, when } from "../teacher/parts";
import type { Me, Run, SchoolApi } from "./api";

/** On a teacher's home page: their school and its trainings, or a box to join one. */
export function MySchool({ api, t, lang, me, changed }: { api: SchoolApi; t: T; lang: Lang; me: Me | null; changed: () => Promise<unknown> }) {
  const [code, setCode] = useState("");
  const { value: list } = useLoad(() => (me ? api.myTrainings() : Promise.resolve([])), [api, me]);
  if (!me)
    return (
      <details className="followed">
        <summary>{t("sc_join")}</summary>
        <p className="muted small">{t("sc_join_note")}</p>
        <form className="row wrap" onSubmit={(e) => e.preventDefault()}>
          <label>{t("sc_code")}<input dir="ltr" maxLength={20} autoComplete="off" value={code} onChange={(e) => setCode(e.target.value)} /></label>
          <Act t={t} disabled={code.trim().length < 6} run={async () => { await api.join(code.trim()); await changed(); }}>{t("sc_join_go")}</Act>
        </form>
      </details>
    );
  return (
    <section className="followed">
      <div className="row between wrap">
        <h2>{t("sc_your_school")}: <bdi>{me.name}</bdi></h2>
        {me.role !== "teacher" && !me.paused && <a className="btn ghost" href="#/school/overview">{t("sc_open_school")}</a>}
      </div>
      {me.paused && <p className="note">{t("sc_paused")}. {t("sc_paused_text")}</p>}
      {list && list.length > 0 && (
        <>
          <h3>{t("sc_my_trainings")}</h3>
          <ul className="people">{list.map((x) => (
            <li key={x.id}><a href={`#/training/${x.id}`}>
              <span className="grow"><b><bdi>{x.title || x.topic}</bdi></b>
                <small>{[x.subject_name, x.topic, x.status === "done" ? `${t("sc_status_done")} · ${pct(x.score)}` : t(`sc_state_${x.state}` as Key, { d: when(x.starts_at, lang) })].join(" · ")}</small></span>
              <span className="chev" aria-hidden /></a></li>
          ))}</ul>
        </>
      )}
      <p><Act t={t} kind="link tight danger" ask={t("sc_leave_q")} run={async () => { await api.leave(); await changed(); }}>{t("sc_leave")}</Act></p>
    </section>
  );
}

/** In a class's settings: does this class belong to the school? */
export function ClassSchool({ api, t, cid, school, me, changed }: { api: SchoolApi; t: T; cid: string; school: string; me: Me | null; changed: () => Promise<unknown> }) {
  if (!me && !school) return null;
  return (
    <section>
      <h2>{t("sc_your_school")}</h2>
      {school ? <p>{t("sc_class_in", { n: school })}</p> : null}
      <p className="muted small">{t("sc_class_in_note")}</p>
      {school ? <Act t={t} kind="btn ghost" run={async () => { await api.linkClass(cid, false); await changed(); }}>{t("sc_class_leave")}</Act>
        : me && <Act t={t} run={async () => { await api.linkClass(cid, true); await changed(); }}>{t("sc_class_join", { n: me.name })}</Act>}
    </section>
  );
}

/** #/training/<id>: the AI trains the teacher. */
export function TrainingRun({ api, t, id }: { api: SchoolApi; t: T; id: string }) {
  const { value: run, setValue, error, reload } = useLoad(() => api.openTraining(id), [api, id]);
  const [text, setText] = useState("");
  const [answer, setAnswer] = useState("");
  if (error) return <ErrorBox t={t} error={error} retry={reload} />;
  if (!run) return <><Loading t={t} /><p className="muted center">{t("sc_run_wait")}</p></>;
  const r: Run = run;
  const next = r.questions.findIndex((q) => q.verdict === undefined);
  return (
    <>
      <a className="link tight" href="#/">{t("sc_back")}</a>
      <h1><bdi>{r.title || r.topic}</bdi></h1>
      <p className="muted">{[r.school, r.subject_name, r.topic, r.objective].filter(Boolean).join(" · ")}</p>
      {r.status === "done" && <p className="note">{t("sc_run_done", { n: pct(r.score) })}</p>}
      <article className="lesson">
        <p dir="auto"><MathText text={r.lesson.intro} /></p>
        <h2>{t("sc_run_ideas")}</h2>
        <ul>{r.lesson.ideas.map((x, i) => <li key={i} dir="auto"><MathText text={x} /></li>)}</ul>
        <h2>{t("sc_run_mis")}</h2>
        <ul className="list">{r.lesson.misconceptions.map((x, i) => <li key={i}><p dir="auto"><b><MathText text={x.wrong} /></b></p><p dir="auto"><MathText text={x.fix} /></p></li>)}</ul>
        <h2>{t("sc_run_method")}</h2>
        <p dir="auto" className="pre"><MathText text={r.lesson.method} /></p>
        <h2>{t("sc_run_activity")}</h2>
        <p dir="auto" className="pre"><MathText text={r.lesson.activity} /></p>
      </article>
      <section>
        <h2>{t("sc_run_chat")}</h2>
        <ul className="list">{r.chat.map((m, i) => <li key={i} className={m.role === "ai" ? "ai" : ""}><p dir="auto" className="pre">{m.role === "ai" ? <MathText text={m.text} /> : <b>{m.text}</b>}</p></li>)}</ul>
        {r.can_ask && (
          <form className="row wrap" onSubmit={(e) => e.preventDefault()}>
            <label className="grow"><span className="sr">{t("sc_run_chat")}</span><textarea dir="auto" rows={2} maxLength={1200} placeholder={t("sc_run_ask_ph")} value={text} onChange={(e) => setText(e.target.value)} /></label>
            <Act t={t} disabled={text.trim().length < 2} run={async () => { setValue(await api.ask(id, text.trim())); setText(""); }}>{t("sc_run_send")}</Act>
          </form>
        )}
      </section>
      <section>
        <h2>{t("sc_run_check")}</h2>
        <ol className="q-list">{r.questions.map((q, i) => (
          <li key={i} className="q">
            <p dir="auto"><b><MathText text={q.q} /></b></p>
            {q.verdict ? (
              <>
                <p dir="auto" className="pre">{q.answer}</p>
                <p className="small" dir="auto"><span className={`tag ${q.verdict === "wrong" ? "st-weak" : "st-resolved"}`}>{t(`v_${q.verdict}` as Key)}</span> {q.feedback}</p>
                {q.expect && <details><summary>{t("sc_run_expect")}</summary><p dir="auto"><MathText text={q.expect} /></p></details>}
              </>
            ) : i === next ? (
              <form onSubmit={(e) => e.preventDefault()}>
                <label>{t("sc_run_answer")}<textarea dir="auto" rows={3} maxLength={3000} value={answer} onChange={(e) => setAnswer(e.target.value)} /></label>
                <Act t={t} disabled={!answer.trim()} run={async () => { setValue(await api.answer(id, i, answer.trim())); setAnswer(""); }}>{t("sc_run_send")}</Act>
              </form>
            ) : null}
          </li>
        ))}</ol>
      </section>
    </>
  );
}
