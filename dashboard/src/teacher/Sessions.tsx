import { useState } from "react";
import MathText from "../MathText";
import { Box, ErrorBox, Facts, Line, Loading, Meta, Meter } from "../ui";
import type { ClassData, SessionType, Target } from "./api";
import { go } from "./Home";
import { Act, pct, Mistakes, targetReady, toIso, Topics, useLoad, when, Who, why, type Ctx } from "./parts";

/** #/c/<class>/sessions · …/sessions/new:<topic> · …/sessions/<id> */
export function Sessions({ ctx, cls, extra }: { ctx: Ctx; cls: ClassData; extra?: string }) {
  const { api, t, lang } = ctx;
  const { value: list, error, reload } = useLoad(() => api.sessions(cls.id), [api, cls.id, extra]);
  const [again, setAgain] = useState<{ topic: string; target: Target } | null>(null);
  const base = `/c/${cls.id}/sessions`;
  if (extra?.startsWith("new")) return <NewSession key={extra} ctx={ctx} cls={cls} topic={again?.topic ?? extra.slice(4)} target={again?.target} close={() => { setAgain(null); go(base); }} />;
  if (extra) return <Report ctx={ctx} id={extra} back={base} again={(topic, students) => { setAgain({ topic, target: { type: "students", students } }); go(`${base}/new:${topic}`); }} />;
  return (
    <Box title={t("l_sessions")} icon="sessions" flush actions={<a className="btn sm" href={`#${base}/new:`}>{t("new_session")}</a>}>
      {error ? <ErrorBox t={t} error={error} retry={reload} /> : !list ? <Loading t={t} /> : list.length === 0 ? <div className="blank"><b>{t("no_sessions")}</b><p className="muted">{t("no_sessions_text")}</p></div> : (
        <ul className="lines">{list.map((s) => (
          <Line key={s.id} href={`#${base}/${s.id}`} icon="sessions" name={s.topic_name} sub={t(`ty_${s.type}`)}
            facts={[[t("l_starts"), when(s.starts_at, lang)], [t("l_done"), <bdi dir="ltr">{s.done}/{s.students}</bdi>]]}
            end={<span className={s.state === "open" ? "tag st-resolved" : "tag"}>{s.state === "waiting" ? t("l_starts") : t(s.state === "open" ? "open_now" : "closed")}</span>} />
        ))}</ul>
      )}
    </Box>
  );
}

function NewSession({ ctx, cls, topic, target: first, close }: { ctx: Ctx; cls: ClassData; topic: string; target?: Target; close: () => void }) {
  const { api, t } = ctx;
  const [topics, setTopics] = useState(topic ? [topic] : []);
  const [type, setType] = useState<SessionType>("explain");
  const [objective, setObjective] = useState("");
  const [target, setTarget] = useState<Target>(first ?? { type: "class" });
  const [page, setPage] = useState("");
  const [reading, setReading] = useState(false);
  const [pageNote, setPageNote] = useState<string | null>(null);
  const [starts, setStarts] = useState("");
  const [due, setDue] = useState("");
  return (
    <Box title={t("new_session")} icon="sessions" actions={<button type="button" className="btn sm ghost" onClick={close}>{t("cancel")}</button>}><form className="parts" onSubmit={(e) => e.preventDefault()}>
      <Who ctx={ctx} cls={cls} value={target} onChange={setTarget} />
      <Topics ctx={ctx} cls={cls} value={topics} onChange={setTopics} single />
      <div className="choices three">{(["explain", "practice", "test"] as const).map((k) => (
        <label key={k} className="choice"><input type="radio" name="type" checked={type === k} onChange={() => setType(k)} /><span><b>{t(`ty_${k}`)}</b><small>{t(`ty_${k}_n`)}</small></span></label>
      ))}</div>
      <label>{t("objective")}<input maxLength={300} placeholder={t("objective_ph")} value={objective} onChange={(e) => setObjective(e.target.value)} /></label>
      <fieldset>
        <legend>{t("book_page")}</legend>
        <p className="muted small">{t("book_page_note")}</p>
        <input type="file" accept="image/*" aria-label={t("book_page")} disabled={reading} onChange={async (e) => {
          const file = e.target.files?.[0];
          e.target.value = "";
          if (!file) return;
          setReading(true);
          setPageNote(null);
          try { setPage(await api.bookPage(cls.id, file)); } catch (x) { setPageNote(why(x, t)); } finally { setReading(false); }
        }} />
        {reading && <p className="note" role="status"><span className="spin" aria-hidden />{t("reading_page")}</p>}
        {pageNote && <p className="note bad" role="status">{pageNote}</p>}
        {page && <label>{t("page_notes")}<textarea dir="auto" rows={8} maxLength={2500} value={page} onChange={(e) => setPage(e.target.value)} /></label>}
      </fieldset>
      <div className="fields">
        <label>{t("starts_at")}<input type="datetime-local" value={starts} onChange={(e) => setStarts(e.target.value)} /></label>
        <label>{t("due_at")}<input type="datetime-local" value={due} onChange={(e) => setDue(e.target.value)} /></label>
      </div>
      <div className="row wrap">
        <Act t={t} disabled={reading || !topics.length || !targetReady(target)} run={async () => { await api.newSession(cls.id, { topic_id: topics[0], type, objective, page, target, starts_at: toIso(starts), due_at: toIso(due) }); close(); }}>{t("set_up")}</Act>
      </div>
    </form></Box>
  );
}

function Report({ ctx, id, back, again }: { ctx: Ctx; id: string; back: string; again: (topic: string, students: string[]) => void }) {
  const { api, t, lang } = ctx;
  const { value: r, error, reload } = useLoad(() => api.session(id), [api, id]);
  if (error) return <ErrorBox t={t} error={error} retry={reload} />;
  if (!r) return <Loading t={t} />;
  const s = r.summary;
  return (
    <>
      <Box title={r.topic_name} icon="sessions" actions={<a className="btn sm ghost" href={`#${back}`}>{t("sessions_back")}</a>}>
        <Facts items={[[t("l_type"), t(`ty_${r.type}`)], [t("l_starts"), when(r.starts_at, lang)], r.objective && [t("l_goal"), r.objective]]} />
      </Box>
      <dl className="tiles">
        <div><dt>{t("col_work")}</dt><dd dir="ltr">{s.done}/{s.students}</dd></div>
        <div><dt>{t("score")}</dt><dd>{pct(s.average)}</dd></div>
        <div><dt>{t("before_after")}</dt>{s.compared ? <><dd>{pct(s.after)}</dd><Meta items={[`${t("before")} ${pct(s.before)}`, t("improved_n", { a: s.improved, b: s.compared })]} /></> : <small>{t("no_compare")}</small>}</div>
      </dl>
      {s.mistakes.length > 0 && <Box title={t("its_mistakes")} icon="exam"><Mistakes list={s.mistakes} t={t} /></Box>}
      <Box title={t("tab_students")} icon="students" flush actions={s.still_weak.length > 0 && <button className="btn sm" onClick={() => again(r.topic_id, s.still_weak)}>{t("again_for", { n: s.still_weak.length })}</button>}>
      <ul className="list">{r.students.map((x) => (
        <li key={x.student}>
          <div className="row between top"><b><bdi>{x.name}</bdi></b>{x.status === "done" ? <span className="num">{pct(x.score)}</span> : <span className="tag">{x.status === "none" ? t("not_started") : `${t("going")} ${x.answered}/${x.total}`}</span>}</div>
          {x.status === "done" && x.after?.estimate != null && <div className="row meter-row"><Meter rate value={x.after.estimate} label={x.name} /><Meta items={[x.before?.estimate != null && `${t("before")} ${pct(x.before.estimate)}`, `${t("after")} ${pct(x.after.estimate)}`]} /></div>}
          {x.answers.length > 0 && <details><summary>{t("details")} ({x.answers.length})</summary><ol>{x.answers.map((a, i) => (
            <li key={i}><p dir="auto"><b><MathText text={a.question} /></b></p><p dir="auto"><span className="muted">{t("his_answer")}: </span>{a.answer ? <MathText text={a.answer} /> : t("blank")}</p>
              <p><span className={`verdict v-${a.verdict}`}>{t(`v_${a.verdict}`)}</span> <bdi><MathText text={a.feedback} /></bdi></p></li>
          ))}</ol></details>}
        </li>
      ))}</ul>
      </Box>
      <p><Act t={t} kind="btn sm ghost danger" ask={t("delete_session_q")} run={async () => { await api.deleteSession(id); go(back); }}>{t("remove")}</Act></p>
    </>
  );
}
