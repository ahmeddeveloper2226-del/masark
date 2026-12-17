import { useCallback, useEffect, useState } from "react";
import type { ApiError } from "../api";
import { day, type Key } from "../i18n";
import MathText from "../MathText";
import { ErrorBox, Loading, Meter } from "../ui";
import type { ClassData, ClassReport, Moved } from "./api";
import { Empty, pct, type Ctx } from "./parts";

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
    <section><h2>{t(title)}</h2><ul className="list">{list.map((p) => (
      <li key={p.student} className="row between"><a className="plain" href={`#/c/${cls.id}/report/${encodeURIComponent(p.student)}`}><b><bdi>{p.name}</bdi></b></a><span className="num" dir="ltr">{pct(p.old)} → {pct(p.now)}</span></li>
    ))}</ul></section>
  );
  const topics = (title: Key, list: ClassReport["fixed"]) => list.length > 0 && (
    <section><h2>{t(title)}</h2><ul className="list">{list.map((x) => <li key={x.topic_id}><b>{x.name}</b><small>{t("students_n", { n: x.students })}</small></li>)}</ul></section>
  );
  return (
    <div className="report">
      <div className="inline no-print">
        <span className="chips">{(["week", "month"] as const).map((p) => <button key={p} className="chip" aria-pressed={period === p} onClick={() => { setPeriod(p); setOn(undefined); }}>{t(`r_${p}`)}</button>)}</span>
        <button className="btn ghost" onClick={() => print()}>{t("rep_print")}</button>
      </div>
      {error ? <ErrorBox t={t} error={error} retry={load} /> : !r ? <Loading t={t} /> : (
        <>
          <div className="row between wrap">
            <h2>{day(r.start, lang)} – {day(r.end, lang)}{r.running && <small> · {t("r_running")}</small>}</h2>
            <span className="row no-print"><button className="link" onClick={() => setOn(shiftDay(r.start, -1))}>{t("r_prev")}</button>
              <button className="link" disabled={r.running} onClick={() => setOn(shiftDay(r.end, 1))}>{t("r_next")}</button></span>
          </div>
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
                  {r.topics.length > 0 && <section><h2>{t("hard_topics")}</h2><ul className="list">{r.topics.map((x) => (
                    <li key={x.topic_id}><div className="row between top"><b>{x.name}</b><a className="link tight no-print" href={`#/c/${cls.id}/sessions/new:${encodeURIComponent(x.topic_id)}`}>{t("make_session")}</a></div>
                      <div className="row meter-row"><Meter value={x.average} label={x.name} /><span className="num">{pct(x.average)}</span></div><small>{t("weak_of", { a: x.students, b: x.of })}</small></li>))}</ul></section>}
                  {r.questions.length > 0 && <section><h2>{t("cp_questions")}</h2><ul className="list">{r.questions.map((q, i) => (
                    <li key={i}><p dir="auto"><MathText text={q.question} /></p><small>{t("cp_got", { n: pct(q.average), s: q.answers })}</small></li>))}</ul></section>}
                  {r.mistakes.length > 0 && <section><h2>{t("rep_mistakes")}</h2><p>{r.mistakes.map((m) => `${t(`mis_${m.mistake}` as Key)} (${m.count})`).join(" · ")}</p></section>}
                </div>
                <div>
                  {people("cp_improved", r.improved)}
                  {people("cp_falling", r.falling)}
                  {topics("r_fixed", r.fixed)}
                  {topics("r_new_weak", r.new_weak)}
                  {r.quiet.length > 0 && <section><h2>{t("cp_quiet")}</h2><p>{r.quiet.join(lang === "ar" ? "، " : ", ")}</p></section>}
                </div>
              </div>
            </>
          )}
        </>
      )}
    </div>
  );
}
