import { useCallback, useEffect, useState } from "react";
import type { ApiError } from "../api";
import { day, type Key } from "../i18n";
import MathText from "../MathText";
import { Box, ErrorBox, Loading, Meter } from "../ui";
import type { ClassData, ClassReport, Moved } from "./api";
import { Empty, Mistakes, pct, type Ctx } from "./parts";

export const shiftDay = (iso: string, days: number) => { const d = new Date(`${iso}T12:00:00Z`); d.setUTCDate(d.getUTCDate() + days); return d.toISOString().slice(0, 10); };

/** One week or month of the whole class, ready to print. */
export function Period({ ctx, cls }: { ctx: Ctx; cls: ClassData }) {
  const { api, t, lang } = ctx;
  const [period, setPeriod] = useState<"week" | "month">("month");
  const [on, setOn] = useState<string | undefined>();
  const [r, setR] = useState<ClassReport | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const load = useCallback(() => {
    let live = true;
    setR(null);
    setError(null);
    api.classReport(cls.id, period, on).then((x) => live && setR(x), (e) => live && setError(e));
    return () => { live = false; };
  }, [api, cls.id, period, on]);
  useEffect(load, [load]);
  const people = (title: Key, list: Moved[]) => list.length > 0 && (
    <Box title={t(title)} icon="students" flush><ul className="list">{list.map((p) => (
      <li key={p.student} className="row between"><a className="plain" href={`#/c/${cls.id}/report/${encodeURIComponent(p.student)}`}><b><bdi>{p.name}</bdi></b></a><span className="num" dir="ltr">{pct(p.old)} → {pct(p.now)}</span></li>
    ))}</ul></Box>
  );
  const topics = (title: Key, list: ClassReport["fixed"]) => list.length > 0 && (
    <Box title={t(title)} icon="work" flush><ul className="list">{list.map((x) => <li key={x.topic_id} className="row between"><b>{x.name}</b><small>{t("students_n", { n: x.students })}</small></li>)}</ul></Box>
  );
  return (
    <div className="report">
      <div className="toolbar">
        <span className="chips no-print">{(["week", "month"] as const).map((p) => <button key={p} className="chip" aria-pressed={period === p} onClick={() => { setPeriod(p); setOn(undefined); }}>{t(`r_${p}`)}</button>)}</span>
        {r && <span className="when"><button className="btn sm ghost no-print" onClick={() => setOn(shiftDay(r.start, -1))}>{t("r_prev")}</button>
          <span><b>{day(r.start, lang)} – {day(r.end, lang)}</b>{r.running && <small>{t("r_running")}</small>}</span>
          <button className="btn sm ghost no-print" disabled={r.running} onClick={() => setOn(shiftDay(r.end, 1))}>{t("r_next")}</button></span>}
        <button className="btn sm no-print" onClick={() => print()}>{t("rep_print")}</button>
      </div>
      {error ? <ErrorBox t={t} error={error} retry={load} /> : !r ? <Loading t={t} /> : (
        <>
          {r.results === 0 && r.given === 0 ? <Empty title={t("r_empty")} text="" /> : (
            <>
              <dl className="tiles">
                <div><dt>{t("r_avg")}</dt><dd>{pct(r.average)}</dd>{r.before != null && <small>{t("r_was", { n: pct(r.before) })}</small>}</div>
                <div><dt>{t("cp_active")}</dt><dd dir="ltr">{r.active}/{r.students}</dd></div>
                {r.given > 0 && <div><dt>{t("r_handed")}</dt><dd>{pct(r.handed / r.given)}</dd></div>}
                <div><dt>{t("r_sessions")}</dt><dd>{r.sessions}</dd></div>
              </dl>
              <div className="cols">
                <div>
                  {r.topics.length > 0 && <Box title={t("hard_topics")} icon="work" flush><ul className="list">{r.topics.map((x) => (
                    <li key={x.topic_id}><div className="row between top"><b>{x.name}</b><a className="btn sm ghost no-print" href={`#/c/${cls.id}/sessions/new:${encodeURIComponent(x.topic_id)}`}>{t("make_session")}</a></div>
                      <div className="row meter-row"><Meter rate value={x.average} label={x.name} /><span className="num">{pct(x.average)}</span></div><small>{t("weak_of", { a: x.students, b: x.of })}</small></li>))}</ul></Box>}
                  {r.questions.length > 0 && <Box title={t("cp_questions")} icon="exam" flush><ul className="list">{r.questions.map((q, i) => (
                    <li key={i}><p dir="auto"><MathText text={q.question} /></p><small>{t("cp_got", { n: pct(q.average), s: q.answers })}</small></li>))}</ul></Box>}
                  {r.mistakes.length > 0 && <Box title={t("rep_mistakes")} icon="exam"><Mistakes list={r.mistakes} t={t} /></Box>}
                </div>
                <div>
                  {people("cp_improved", r.improved)}
                  {people("cp_falling", r.falling)}
                  {topics("r_fixed", r.fixed)}
                  {topics("r_new_weak", r.new_weak)}
                  {r.quiet.length > 0 && <Box title={t("cp_quiet")} icon="students"><div className="chips small-chips">{r.quiet.map((n, i) => <span key={i} className="tag"><bdi>{n}</bdi></span>)}</div></Box>}
                </div>
              </div>
            </>
          )}
        </>
      )}
    </div>
  );
}
