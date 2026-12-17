import { useCallback, useEffect, useState } from "react";
import { ApiError, type Academic, type Api, type Assessment, type Event, type Homework, type Plan, type Progress, type Student, type Topic } from "./api";
import { day, gradeName, type Key, type Lang, type T } from "./i18n";
import { Papers } from "./Papers";
import { ErrorBox, Loading, Meter, StatusTag } from "./ui";
import MathText from "./MathText";
import type { SharedReport } from "./teacher/api";
import { SharedReports } from "./teacher/Report";

interface Data { progress?: Progress; homework?: Homework; academic?: Academic; timeline?: Event[]; plan?: Plan; reports?: SharedReport[] }
interface Props { api: Api; t: T; lang: Lang; student: Student; teacher: boolean; back: () => void; left: () => void; embedded?: boolean }

export function StudentPage({ api, t, lang, student, teacher, back, left, embedded }: Props) {
  const [data, setData] = useState<Data | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const shares = (s: Student["scopes"][number]) => student.scopes.includes(s);

  const load = useCallback(() => {
    setError(null);
    const want = <V,>(scope: Student["scopes"][number], get: (uid: string) => Promise<V>) =>
      student.scopes.includes(scope) ? get(student.uid) : Promise.resolve(undefined);
    Promise.all([want("progress", api.progress), want("progress", api.homework), want("results", api.academic), want("results", api.timeline), want("plan", api.plan), teacher || embedded ? Promise.resolve(undefined) : want("results", api.sharedReports)])
      .then(([progress, homework, academic, timeline, plan, reports]) => setData({ progress, homework, academic, timeline, plan, reports }), setError);
  }, [api, student, teacher, embedded]);
  useEffect(load, [load]);

  const stop = async () => {
    if (!confirm(t("unfollow_q", { name: student.name }))) return;
    try { await api.unfollow(student.uid); left(); } catch { alert(t("err_any")); }
  };

  const body = error?.status === 404
        ? <div className="empty"><p>{t("gone")}</p><button className="btn" onClick={left}>{t("back")}</button></div>
        : error ? <ErrorBox t={t} error={error} retry={load} />
        : !data ? <Loading t={t} />
        : <div className="cols">
            <div>
              {data.reports && data.reports.length > 0 && <SharedReports list={data.reports} t={t} lang={lang} />}
              <section>
                <h2>{t("needs_work")}</h2>
                {shares("results") && data.academic ? <NeedsWork a={data.academic} t={t} lang={lang} /> : <NotShared t={t} />}
              </section>
              {teacher && shares("results") && <Papers api={api} t={t} lang={lang} student={student} changed={load} />}
              {data.academic && (
                <section>
                  <h2>{t("results")}</h2>
                  {data.academic.recent.length === 0 && <p className="muted">{t("no_results")}</p>}
                  <ul className="list">{data.academic.recent.map((a) => <Result key={a.id} a={a} t={t} lang={lang} teacher={teacher} />)}</ul>
                </section>
              )}
              {data.timeline && data.timeline.length > 0 && (
                <section>
                  <h2>{t("timeline")}</h2>
                  <Timeline events={data.timeline} t={t} lang={lang} />
                </section>
              )}
            </div>
            <div>
              <section>
                <h2>{t("progress")}</h2>
                {data.progress ? <Lectures p={data.progress} t={t} /> : <NotShared t={t} />}
              </section>
              {data.homework && (
                <section>
                  <h2>{t("homework")}</h2>
                  <HomeworkList h={data.homework} t={t} lang={lang} />
                </section>
              )}
              {data.academic && data.academic.subjects.length > 0 && (
                <section>
                  <h2>{t("level")}</h2>
                  <p className="muted small">{t("level_note")}</p>
                  <ul className="meters">
                    {data.academic.subjects.map((s) => (
                      <li key={s.subject_slug}>
                        <div className="row between"><b>{s.subject_name}</b><span className="num">{Math.round(s.level * 100)}%</span></div>
                        <Meter value={s.level} label={s.subject_name} />
                        <small>{t("topics_n", { n: s.topics })}{s.needs_work > 0 && ` · ${t("weak_n", { n: s.needs_work })}`}</small>
                      </li>
                    ))}
                  </ul>
                </section>
              )}
              {student.subjects.length === 0 && <section>
                <h2>{t("plan")}</h2>
                {data.plan ? <Week p={data.plan} t={t} lang={lang} /> : <NotShared t={t} />}
              </section>}
            </div>
          </div>;
  if (embedded) return body; // a parent's page has its own head (parent/Family.tsx)

  return (
    <main className="page">
      <button className="link back" onClick={back}><span className="chev flip" aria-hidden />{t("back")}</button>
      <div className="head">
        <div className="grow">
          <h1><bdi>{student.name}</bdi></h1>
          <p className="muted">{gradeName(student.grade, lang, t)}</p>
          {student.subjects.length > 0 && data?.academic && <p className="muted small">{t("only_subject", { s: data.academic.subjects[0]?.subject_name ?? data.progress?.progress.subjects[0]?.subject_name ?? t("subject") })}</p>}
        </div>
        <button className="link danger" onClick={stop}>{t("unfollow")}</button>
      </div>
      {body}
    </main>
  );
}

const NotShared = ({ t }: { t: T }) => <p className="muted">{t("not_shared")}</p>;

function NeedsWork({ a, t, lang }: { a: Academic; t: T; lang: Lang }) {
  return (
    <>
      {a.needs_work.length === 0 && <p className="muted">{t("nothing_weak")}</p>}
      <ul className="list">{a.needs_work.map((x) => <TopicRow key={x.topic_id} x={x} t={t} lang={lang} />)}</ul>
      {a.resolved.length > 0 && (
        <>
          <h3>{t("fixed")}</h3>
          <ul className="list">{a.resolved.map((x) => <TopicRow key={x.topic_id} x={x} t={t} lang={lang} />)}</ul>
        </>
      )}
    </>
  );
}

function TopicRow({ x, t, lang }: { x: Topic; t: T; lang: Lang }) {
  const facts = [x.subject_name, t("answers", { n: x.count }), x.confidence === "low" && t("low"), x.teacher_verified && t("by_teacher")];
  return (
    <li>
      <div className="row between top">
        <b>{x.name}</b>
        <StatusTag status={x.status} t={t} />
      </div>
      <div className="row meter-row">
        <Meter value={x.estimate ?? 0} label={x.name} />
        <span className="num">{Math.round((x.estimate ?? 0) * 100)}%</span>
      </div>
      <small>{facts.filter(Boolean).join(" · ")}</small>
      {x.history.length > 1 && (
        <small className="path">
          {x.history.map((h) => `${t(`st_${h.status}`)} (${day(h.at, lang)})`).join(lang === "ar" ? " ← " : " → ")}
        </small>
      )}
    </li>
  );
}

function Result({ a, t, lang, teacher }: { a: Assessment; t: T; lang: Lang; teacher: boolean }) {
  const n = (v: number) => (Number.isInteger(v) ? v : v.toFixed(1));
  const result = a.marks != null && a.max_marks != null ? `${n(a.marks)}/${n(a.max_marks)}` : a.score == null ? "—" : `${Math.round(a.score * 100)}%`;
  const items = a.source === "self_rating" ? [] : a.items;
  return (
    <li>
      <div className="row between top">
        <span><b>{a.subject_name}</b> · {a.title}</span>
        <span className="num" dir="ltr">{result}</span>
      </div>
      <small>{t(`kind_${a.kind}` as Key)} · {t(`src_${a.source}` as Key)} · {day(a.at, lang)}</small>
      {items.length > 0 && (
        <details>
          <summary>{t("details")} ({items.length})</summary>
          <ol>
            {items.map((i, k) => (
              <li key={k}>
                <p dir="auto"><b><MathText text={i.question} /></b></p>
                {teacher && i.answer && <p dir="auto"><span className="muted">{t("his_answer")}: </span><MathText text={i.answer} /></p>}
                <p><span className={`verdict v-${i.verdict}`}>{i.max_marks ? `${n(i.marks ?? 0)}/${n(i.max_marks)}` : t(`v_${i.verdict}`)}</span> <bdi><MathText text={i.feedback ?? ""} /></bdi></p>
              </li>
            ))}
          </ol>
        </details>
      )}
    </li>
  );
}

function Lectures({ p, t }: { p: Progress; t: T }) {
  const { behind, progress } = p;
  if (progress.total === 0) return <p className="muted">{t("no_lectures")}</p>;
  return (
    <>
      <p className={behind.behind ? "note bad" : "note"}>
        {behind.overdue_items === 0 ? t("on_track")
          : behind.behind ? t("overdue", { n: behind.overdue_items, d: behind.oldest_days })
          : t("overdue_one", { n: behind.overdue_items })}
      </p>
      <ul className="meters">
        {progress.subjects.map((s) => (
          <li key={s.subject_slug}>
            <div className="row between"><b>{s.subject_name}</b><span className="num">{Math.round(s.percent)}%</span></div>
            <Meter value={s.percent / 100} label={s.subject_name} />
            <small>{t("lectures", { a: s.completed, b: s.total })}</small>
          </li>
        ))}
      </ul>
    </>
  );
}

function HomeworkList({ h, t, lang }: { h: Homework; t: T; lang: Lang }) {
  const row = (i: Homework["open"][number]) => (
    <li key={i.lecture_id}>
      <div className="row between top">
        <span><b>{i.subject_name}</b> · {i.lecture_title}</span>
        <span className={`tag hw-${i.status}`}>{i.status === "checked" && i.score != null ? `${Math.round(i.score * 100)}%` : t(`hw_${i.status}`)}</span>
      </div>
      {i.late && i.due && <small className="warn">{t("hw_late", { d: day(i.due, lang) })}</small>}
    </li>
  );
  if (h.open.length + h.done.length === 0) return <p className="muted">{t("no_homework")}</p>;
  return (
    <>
      <p className={h.counts.late > 0 || h.counts.stuck > 0 ? "note bad" : "note"}>
        {h.open.length === 0 ? t("hw_all_done") : [t("hw_left", { n: h.open.length }), h.counts.late > 0 && t("hw_late_n", { n: h.counts.late }), h.counts.stuck > 0 && t("hw_stuck_n", { n: h.counts.stuck })].filter(Boolean).join(" · ")}
      </p>
      <ul className="list">{h.open.slice(0, 6).map(row)}</ul>
      {h.open.length > 6 && <details><summary>{t("hw_more", { n: h.open.length - 6 })}</summary><ul className="list">{h.open.slice(6).map(row)}</ul></details>}
      {h.done.length > 0 && <details><summary>{t("hw_done_list")} ({h.done.length})</summary><ul className="list">{h.done.map(row)}</ul></details>}
    </>
  );
}

function Timeline({ events, t, lang }: { events: Event[]; t: T; lang: Lang }) {
  const what = (e: Event) => e.type === "lecture" ? t("tl_lecture") : e.type === "topic" ? t(`tl_${e.status}` as Key) : t(`kind_${e.kind}` as Key);
  const row = (e: Event, k: number) => (
    <li key={k}>
      <time dateTime={e.at}>{day(e.at, lang)}</time>
      <span className="grow"><bdi>{e.title || what(e)}</bdi><small>{e.subject_name} · {what(e)}</small></span>
      {e.type === "result" && e.score != null && <span className="num">{Math.round(e.score * 100)}%</span>}
    </li>
  );
  return (
    <>
      <ul className="line">{events.slice(0, 8).map(row)}</ul>
      {events.length > 8 && <details><summary>{t("older")} ({events.length - 8})</summary><ul className="line">{events.slice(8).map(row)}</ul></details>}
    </>
  );
}

function Week({ p, t, lang }: { p: Plan; t: T; lang: Lang }) {
  if (!p.has_plan || p.tasks.length === 0) return <p className="muted">{t("no_plan")}</p>;
  const days = [...new Set(p.tasks.map((x) => x.day))].sort();
  return (
    <>
      <p className="muted">{t("plan_done", { a: p.tasks.filter((x) => x.is_done).length, b: p.tasks.length })}</p>
      {days.map((d) => (
        <div key={d} className={d === p.today ? "day now" : "day"}>
          <h3>{d === p.today ? t("today") : day(d, lang, true)}</h3>
          <ul>
            {p.tasks.filter((x) => x.day === d).map((x) => (
              <li key={x.id} className={x.is_done ? "done" : ""}>
                <span className="tick" aria-hidden>{x.is_done ? "✓" : ""}</span>
                <span className="grow">{x.subject_name} · {x.lecture_title}
                  <small>{t(x.kind === "homework" ? "homework_task" : x.kind)} · {t("minutes", { n: x.estimated_minutes })}</small></span>
              </li>
            ))}
          </ul>
        </div>
      ))}
    </>
  );
}
