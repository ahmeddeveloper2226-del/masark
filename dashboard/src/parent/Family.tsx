import { useCallback, useEffect, useState } from "react";
import type { Api, ApiError, Student } from "../api";
import { day, gradeName, type Key, type Lang, type T } from "../i18n";
import MathText from "../MathText";
import { StudentPage } from "../StudentPage";
import type { SharedReport } from "../teacher/api";
import { Weeks } from "../teacher/ClassPage";
import { num, pct, useLoad } from "../teacher/parts";
import { shiftDay as shift } from "../teacher/Period";
import { SharedReports } from "../teacher/Report";
import { ErrorBox, Loading, Meter, StatusTag } from "../ui";
import type { AlertSettings, Child, ChildNow, FamilyHome, Period, Report, Task, Trained } from "./api";

interface Ctx { api: Api; t: T; lang: Lang }
const link = (uid: string, ...rest: string[]) => `#/${["s", uid, ...rest].map(encodeURIComponent).join("/")}`;
const signed = (v: number) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(Math.round(v * 100))}%`;
const MARK = { good: "✓", watch: "•", attention: "!", new: "…" } as const;

const State = ({ c, t }: { c: Child; t: T }) => <span className={`tag fs-${c.state}`}><span aria-hidden>{MARK[c.state]}</span> {t(`fs_${c.state}`)}</span>;
const Reasons = ({ list }: { list: string[] }) => <ul className="reasons">{list.map((r) => <li key={r}>{r}</li>)}</ul>;

/** The first page: every child with how it goes and why, then what is new. */
export function FamilyHomePage({ ctx: { api, t, lang }, add }: { ctx: Ctx; add: React.ReactNode }) {
  const { value: home, error, reload } = useLoad(() => api.family.home(), [api]);
  useEffect(() => { if (home?.unseen) api.family.seen().catch(() => {}); }, [api, home]); // the "new" marks stay until the next visit
  if (error) return <ErrorBox t={t} error={error} retry={reload} />;
  if (!home) return <Loading t={t} />;
  return (
    <>
      <h1>{t("fam_title")}</h1>
      {home.children.length === 0
        ? <section className="empty"><h2>{t("fam_none")}</h2><p className="muted">{t("fam_none_text")}</p>{add}</section>
        : <div className="cols family">
            <div>
              <ul className="kids">{home.children.map((c) => <li key={c.uid}><ChildCard c={c} t={t} lang={lang} /></li>)}</ul>
              <details className="followed"><summary>{t("fam_add")}</summary>{add}</details>
            </div>
            <div>
              <News home={home} t={t} lang={lang} />
              <Settings api={api} t={t} start={home.settings} />
            </div>
          </div>}
    </>
  );
}

function ChildCard({ c, t, lang }: { c: Child; t: T; lang: Lang }) {
  return (
    <a className="kid" href={link(c.uid)}>
      <div className="row between wrap">
        <div className="row"><span className="avatar" aria-hidden>{c.name.slice(0, 1).toUpperCase()}</span>
          <div><b className="kid-name"><bdi>{c.name}</bdi></b><small>{gradeName(c.grade, lang, t)}</small></div></div>
        <State c={c} t={t} />
      </div>
      <Reasons list={c.reasons} />
      <Facts c={c} t={t} />
    </a>
  );
}

const Facts = ({ c, t }: { c: Child; t: T }) => (
  <div className="facts">
    {c.average != null && <span><b className="num">{pct(c.average)}</b> {t("fam_avg")}{c.change != null && <small> ({t("fam_change", { n: signed(c.change) })})</small>}</span>}
    {c.unfinished != null && <span><b className="num">{c.unfinished}</b> {t("fam_late")}</span>}
    {c.weak != null && <span><b className="num">{c.weak}</b> {t("fam_weak")}</span>}
  </div>
);

function News({ home, t, lang }: { home: FamilyHome; t: T; lang: Lang }) {
  const to = (a: FamilyHome["alerts"][number]) =>
    a.report ? link(a.student, "report", a.report.period, a.report.on) : a.kind === "teacher_report" ? link(a.student, "report") : link(a.student);
  const row = (a: FamilyHome["alerts"][number]) => (
    <li key={a.id}>
      <a className={`news n-${a.tone}`} href={to(a)}>
        <small><bdi>{a.name}</bdi> · {day(a.at, lang)}{!a.seen && <b className="new"> · {t("news_new")}</b>}</small>{a.text}
      </a>
    </li>
  );
  return (
    <section>
      <h2>{t("news")}</h2>
      {home.alerts.length === 0 && <p className="muted">{t("no_news")}</p>}
      <ul className="list">{home.alerts.slice(0, 6).map(row)}</ul>
      {home.alerts.length > 6 && <details><summary>{t("older")} ({home.alerts.length - 6})</summary><ul className="list">{home.alerts.slice(6).map(row)}</ul></details>}
    </section>
  );
}

function Settings({ api, t, start }: { api: Api; t: T; start: AlertSettings }) {
  const [on, setOn] = useState(start);
  const [bad, setBad] = useState(false);
  const flip = async (k: keyof AlertSettings) => {
    const was = on;
    setOn({ ...was, [k]: !was[k] });
    setBad(false);
    try { setOn(await api.family.settings({ [k]: !was[k] })); } catch { setOn(was); setBad(true); }
  };
  return (
    <fieldset>
      <legend>{t("alerts_about")}</legend>
      {(["missed", "changes", "reports"] as const).map((k) => (
        <label key={k} className="tickbox"><input type="checkbox" checked={on[k]} onChange={() => flip(k)} />{t(`al_${k}`)}</label>
      ))}
      {bad && <p role="status" className="note bad">{t("err_any")}</p>}
      <p className="muted small">{t("alerts_where")} <a className="link tight" href="/get">{t("get_app")}</a></p>
    </fieldset>
  );
}

// ---------------------------------------------------------------- one child
export function ChildPage({ ctx, student, brothers, tab, extra, on, left }: {
  ctx: Ctx; student: Student; brothers: Student[]; tab?: string; extra?: string; on?: string; left: () => void;
}) {
  const { api, t, lang } = ctx;
  const { value: now, error, reload } = useLoad(() => api.family.child(student.uid), [api, student.uid]);
  const stop = async () => {
    if (!confirm(t("unfollow_q", { name: student.name }))) return;
    try { await api.unfollow(student.uid); left(); } catch { alert(t("err_any")); }
  };
  const tabs: [string, Key][] = [["", "tab_now"], ["report", "tab_report"], ["more", "tab_more"]];
  const here = tab === "report" || tab === "more" ? tab : "";
  return (
    <main className="page">
      <a className="link back" href="#/"><span className="chev flip" aria-hidden />{t("fam_all")}</a>
      {brothers.length > 1 && (
        <nav className="chips no-print" aria-label={t("fam_title")}>
          {brothers.map((b) => <a key={b.uid} className="chip plain" aria-current={b.uid === student.uid ? "page" : undefined} href={link(b.uid, ...(here ? [here] : []))}><bdi>{b.name}</bdi></a>)}
        </nav>
      )}
      <div className="head kid-head">
        <div className="grow"><h1><bdi>{student.name}</bdi></h1><p className="muted">{gradeName(student.grade, lang, t)}</p></div>
        {now && <State c={now} t={t} />}
      </div>
      <nav className="tabs no-print">{tabs.map(([k, label]) => <a key={k} href={link(student.uid, ...(k ? [k] : []))} aria-current={here === k ? "page" : undefined}>{t(label)}</a>)}</nav>
      {error?.status === 404
        ? <div className="empty"><p>{t("gone")}</p><button className="btn" onClick={left}>{t("fam_all")}</button></div>
        : error ? <ErrorBox t={t} error={error} retry={reload} />
        : here === "report" ? <Reports key={`${extra}/${on}`} ctx={ctx} student={student} start={extra === "month" ? "month" : "week"} first={on} />
        : here === "more" ? <><StudentPage embedded api={api} t={t} lang={lang} student={student} teacher={false} back={left} left={left} /><button className="link danger no-print" onClick={stop}>{t("unfollow")}</button></>
        : !now ? <Loading t={t} /> : <Now c={now} t={t} lang={lang} />}
    </main>
  );
}

function Now({ c, t, lang }: { c: ChildNow; t: T; lang: Lang }) {
  const task = (x: Task) => <span><b>{x.subject_name}</b> · {t(`ft_${x.type}`)}{x.title && <> · <bdi>{x.title}</bdi></>}</span>;
  const progress = c.scopes.includes("progress"), days = [...new Set(c.upcoming.map((x) => x.day))];
  const hidden = <p className="muted">{t("not_shared_part")}</p>;
  return (
    <>
      <div className={`panel sum-${c.state}`}><Reasons list={c.reasons} /><Facts c={c} t={t} /></div>
      <div className="cols">
        <div>
          <section>
            <h2>{t("f_late")}</h2>
            {!progress ? hidden : c.late.length === 0 ? <p className="muted">{t("f_late_none")}</p>
              : <ul className="list">{c.late.map((x, i) => <li key={i}>{task(x)}<small className="warn">{t("was_due", { d: day(x.due, lang) })}{x.from_teacher && ` · ${t("from_teacher")}`}</small></li>)}</ul>}
          </section>
          <section>
            <h2>{t("f_training")}</h2>
            {!c.training ? hidden : c.training.length === 0 ? <p className="muted">{t("f_training_none")}</p>
              : <><p className="muted small">{t("f_training_note")}</p><TrainedList list={c.training} t={t} lang={lang} /></>}
          </section>
        </div>
        <div>
          <section>
            <h2>{t("f_next")}</h2>
            {!progress ? hidden : days.length === 0 ? <p className="muted">{t("f_next_none")}</p>
              : days.map((d) => <div key={d} className={d === c.today ? "day now" : "day"}><h3>{d === c.today ? t("today") : day(d, lang, true)}</h3>
                  <ul>{c.upcoming.filter((x) => x.day === d).map((x, i) => <li key={i}>{task(x)}</li>)}</ul></div>)}
          </section>
          {c.weeks && (
            <section>
              <h2>{t("f_weeks")}</h2>
              {c.weeks.every((w) => !w.results) ? <p className="muted">{t("f_weeks_none")}</p> : <Weeks weeks={c.weeks} ctx={{ t, lang }} />}
            </section>
          )}
        </div>
      </div>
    </>
  );
}

const OUT = { fixed: "good", better: "good", same: "bad", waiting: "wait" } as const;
const TrainedList = ({ list, t, lang }: { list: Trained[]; t: T; lang: Lang }) => (
  <ul className="list">{list.map((x) => (
    <li key={x.topic_id}>
      <div className="row between top"><b>{x.name}</b><span className={`tag oc-${OUT[x.outcome]}`}>{t(`oc_${x.outcome}`)}</span></div>
      <small>{[x.subject_name, t("f_runs", { n: x.sessions }), x.before != null && t("f_before", { a: pct(x.before) }), x.now != null && t("f_now", { b: pct(x.now) }),
        x.test_on && t("f_test_on", { d: day(x.test_on, lang) }), x.by_teacher && t("f_by_teacher")].filter(Boolean).join(" · ")}</small>
    </li>
  ))}</ul>
);

// ---------------------------------------------------------------- reports
function Reports({ ctx: { api, t, lang }, student, start, first }: { ctx: Ctx; student: Student; start: Period; first?: string }) {
  const [period, setPeriod] = useState<Period>(start);
  const [on, setOn] = useState<string | undefined>(first);
  const [subject, setSubject] = useState("");
  const [r, setR] = useState<Report | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [shared, setShared] = useState<SharedReport[]>([]);
  const [subjects, setSubjects] = useState<[string, string][]>([]);
  const { uid } = student, results = student.scopes.includes("results"), progress = student.scopes.includes("progress");

  const load = useCallback(() => {
    let live = true; // a slow answer must not replace the one asked for after it
    setR(null);
    setError(null);
    api.family.report(uid, period, on, subject || undefined).then((x) => live && setR(x), (e) => live && setError(e));
    return () => { live = false; };
  }, [api, uid, period, on, subject]);
  useEffect(load, [load]);
  useEffect(() => {
    if (results) api.sharedReports(uid).then(setShared, () => {});
    if (results) api.academic(uid).then((a) => setSubjects(a.subjects.map((s) => [s.subject_slug, s.subject_name])), () => {});
    else if (progress) api.progress(uid).then((p) => setSubjects(p.progress.subjects.map((s) => [s.subject_slug, s.subject_name])), () => {});
  }, [api, uid, results, progress]);

  return (
    <div className="report">
      <div className="inline no-print">
        <span className="chips">{(["week", "month"] as const).map((p) => <button key={p} className="chip" aria-pressed={period === p} onClick={() => { setPeriod(p); setOn(undefined); }}>{t(`r_${p}`)}</button>)}</span>
        {subjects.length > 1 && <select className="by-subject" aria-label={t("r_subject")} value={subject} onChange={(e) => setSubject(e.target.value)}><option value="">{t("r_all")}</option>{subjects.map(([k, n]) => <option key={k} value={k}>{n}</option>)}</select>}
        <button className="btn ghost" onClick={() => print()}>{t("rep_print")}</button>
      </div>
      {error ? <ErrorBox t={t} error={error} retry={load} /> : !r ? <Loading t={t} /> : (
        <>
          <div className="row between wrap">
            <h2>{day(r.start, lang)} – {day(r.end, lang)}{r.running && <small> · {t("r_running")}</small>}</h2>
            <span className="row no-print"><button className="link" onClick={() => setOn(shift(r.start, -1))}>{t("r_prev")}</button>
              <button className="link" disabled={r.running} onClick={() => setOn(shift(r.end, 1))}>{t("r_next")}</button></span>
          </div>
          <ReportBody r={r} t={t} lang={lang} />
        </>
      )}
      {shared.length > 0 && <div className="no-print"><SharedReports list={shared} t={t} lang={lang} /></div>}
    </div>
  );
}

function ReportBody({ r, t, lang }: { r: Report; t: T; lang: Lang }) {
  if (!r.days && ![r.missed, r.open, r.late_homework].some((x) => x?.length)) return <div className="empty"><p>{t("r_empty")}</p></div>;
  const tile = (label: Key, value: string | number | null | undefined, note?: string) =>
    value != null && <div><dt>{t(label)}</dt><dd>{value}</dd>{note && <small>{note}</small>}</div>;
  const topics = (label: Key, list: Report["open"]) => !!list?.length && (
    <section><h2>{t(label)}</h2><ul className="list">{list.map((x) => (
      <li key={x.topic_id} className="row between top"><span><b>{x.name}</b><small>{x.subject_name}</small></span>{x.status && <StatusTag status={x.status} t={t} />}</li>
    ))}</ul></section>
  );
  const fresh = new Set(r.new_weak?.map((x) => x.topic_id)), given = (r.handed ?? 0) + (r.missed?.length ?? 0);
  return (
    <>
      <dl className="tiles">
        {tile("r_avg", r.average == null ? null : pct(r.average), r.before == null ? undefined : t("r_was", { n: pct(r.before) }))}
        {tile("r_lectures", r.lectures)}
        {given > 0 && tile("r_handed", `${r.handed}/${given}`)}
        {tile("r_sessions", r.sessions)}
        {tile("r_days", r.days)}
      </dl>
      {r.advice.length > 0 && <section className="panel"><h2>{t("r_advice")}</h2><Reasons list={r.advice} /></section>}
      <div className="cols">
        <div>
          {!!r.missed?.length && <section><h2>{t("r_missed")}</h2><ul className="list">{r.missed.map((x, i) => <li key={i}><b>{x.subject_name}</b> · {t(`ft_${x.type}`)} · <bdi>{x.title}</bdi></li>)}</ul></section>}
          {!!r.late_homework?.length && <section><h2>{t("r_late_hw")}</h2><ul className="list">{r.late_homework.map((x, i) => <li key={i}><b>{x.subject_name}</b> · <bdi>{x.title}</bdi></li>)}</ul></section>}
          {topics("r_new_weak", r.new_weak)}
          {topics("r_fixed", r.fixed)}
          {topics("r_open", r.open?.filter((x) => !fresh.has(x.topic_id)) ?? null)}
          {!!r.hardest?.length && <section><h2>{t("r_questions")}</h2>
            {!!r.mistakes?.length && <p className="chips small-chips">{r.mistakes.map((m) => <span key={m.mistake} className="tag st-weak">{t(`mis_${m.mistake}` as Key)} ({m.count})</span>)}</p>}
            <ul className="list">{r.hardest.map((q, i) => <li key={i}><p dir="auto"><MathText text={q.question} /></p><small>{[q.subject_name, q.topic, q.out_of && t("r_lost", { a: num(q.lost), b: num(q.out_of) })].filter(Boolean).join(" · ")}</small></li>)}</ul></section>}
          {!!r.training?.length && <section><h2>{t("r_training")}</h2><TrainedList list={r.training} t={t} lang={lang} /></section>}
        </div>
        <div>
          {(r.history?.filter((h) => h.average != null).length ?? 0) > 1 && <section><h2>{t("r_history")}</h2><Weeks weeks={r.history!.map((h) => ({ week: h.start, average: h.average, results: h.results }))} ctx={{ t, lang }} /></section>}
          {!!r.subjects?.length && <section><h2>{t("r_subjects")}</h2><ul className="meters">{r.subjects.map((s) => (
            <li key={s.subject_slug}><div className="row between"><b>{s.subject_name}</b><span className="num">{pct(s.now)}</span></div><Meter value={s.now} label={s.subject_name} />
              {s.old != null && <small>{t("r_was", { n: pct(s.old) })}</small>}</li>))}</ul></section>}
          {!!r.results?.length && <section><h2>{t("r_results")}</h2><ul className="list">{r.results.map((x, i) => (
            <li key={i}><div className="row between top"><span><b>{x.subject_name}</b> · <bdi>{x.title || t(`kind_${x.kind}` as Key)}</bdi></span>
              <span className="num" dir="ltr">{x.marks != null && x.max_marks != null ? `${num(x.marks)}/${num(x.max_marks)}` : pct(x.score)}</span></div>
              <small>{t(`kind_${x.kind}` as Key)} · {t(`src_${x.source}` as Key)} · {day(x.at, lang)}</small></li>))}</ul></section>}
        </div>
      </div>
    </>
  );
}
