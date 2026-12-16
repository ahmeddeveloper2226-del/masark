import { useState } from "react";
import { day, type Key, type Lang, type T } from "../i18n";
import { ErrorBox, Loading, Meter, StatusTag } from "../ui";
import type { ReportData, SharedReport } from "./api";
import { Act, num, pct, useLoad, type Ctx } from "./parts";

/** The numbers of one student in one subject. The teacher, the student's parents and the printer all see this. */
export function ReportView({ d, t, lang }: { d: ReportData; t: T; lang: Lang }) {
  return (
    <div className="report">
      <dl className="tiles">
        <div><dt>{t("col_level")}</dt><dd>{pct(d.level)}</dd></div>
        <div><dt>{t("avg_recent")}</dt><dd>{pct(d.recent)}</dd>{d.change != null && <small>{t("vs_before", { n: `${d.change > 0 ? "+" : d.change < 0 ? "−" : ""}${Math.abs(Math.round(d.change * 100))}%` })}</small>}</div>
        {d.given != null && d.given > 0 && <div><dt>{t("homework")}</dt><dd dir="ltr">{d.given - (d.missing ?? 0)}/{d.given}</dd><small>{t("rep_work", { a: d.given - (d.missing ?? 0), b: d.given })}</small></div>}
      </dl>
      {d.topics.length > 0 && <section><h3>{t("rep_topics")}</h3><ul className="list">{d.topics.map((x, i) => (
        <li key={i}><div className="row between top"><b>{x.name}</b><StatusTag status={x.status} t={t} /></div>
          <div className="row meter-row"><Meter value={x.estimate ?? 0} label={x.name} /><span className="num">{pct(x.estimate)}</span></div>
          {x.first != null && x.estimate != null && Math.abs(x.first - x.estimate) >= 0.05 && <small>{t("rep_first", { n: pct(x.first) })}</small>}</li>
      ))}</ul></section>}
      {d.sessions.length > 0 && <section><h3>{t("rep_sessions")}</h3><ul className="list">{d.sessions.map((x, i) => (
        <li key={i}><div className="row between top"><span><b>{x.topic}</b> · {t(`ty_${x.type}`)}</span><span className="num">{pct(x.score)}</span></div>
          <small>{[day(x.at, lang), x.before != null && x.after != null && `${t("before")} ${pct(x.before)} · ${t("after")} ${pct(x.after)}`].filter(Boolean).join(" · ")}</small></li>
      ))}</ul></section>}
      {d.results.length > 0 && <section><h3>{t("rep_results")}</h3><ul className="list">{d.results.map((x, i) => (
        <li key={i}><div className="row between top"><span><b><bdi>{x.title || t(`kind_${x.kind}` as Key)}</bdi></b></span><span className="num" dir="ltr">{x.marks != null && x.max_marks != null ? `${num(x.marks)}/${num(x.max_marks)}` : pct(x.score)}</span></div>
          <small>{t(`kind_${x.kind}` as Key)} · {t(`src_${x.source}` as Key)} · {day(x.at, lang)}</small></li>
      ))}</ul></section>}
      {d.mistakes.length > 0 && <section><h3>{t("rep_mistakes")}</h3><p>{d.mistakes.map((m) => `${t(`mis_${m.mistake}` as Key)} (${m.count})`).join(" · ")}</p></section>}
    </div>
  );
}

export function ReportPage({ ctx, cid, uid }: { ctx: Ctx; cid: string; uid: string }) {
  const { api, t, lang } = ctx;
  const { value: r, error, reload } = useLoad(() => api.report(cid, uid), [api, cid, uid]);
  const [f, set] = useState({ comment: "", share_student: true, share_parents: true });
  const [saved, setSaved] = useState(false);
  return (
    <main className="page report-page">
      <a className="link back" href={`#/c/${cid}/students`}><span className="chev flip" aria-hidden />{t("back_class")}</a>
      {error ? <ErrorBox t={t} error={error} retry={reload} /> : !r ? <Loading t={t} /> : (
        <>
          <div className="head"><h1 className="grow">{t("rep_title", { name: r.name })}</h1><button className="btn ghost no-print" onClick={() => print()}>{t("rep_print")}</button></div>
          <div className="cols">
            <ReportView d={r.data} t={t} lang={lang} />
            <div>
              <form onSubmit={(e) => e.preventDefault()}>
                <label>{t("rep_comment")}<textarea dir="auto" rows={5} maxLength={2000} placeholder={t("rep_comment_ph")} value={f.comment} onChange={(e) => { setSaved(false); set({ ...f, comment: e.target.value }); }} /></label>
                <div className="no-print">
                  <label className="tickbox"><input type="checkbox" checked={f.share_student} onChange={(e) => set({ ...f, share_student: e.target.checked })} />{t("share_student")}</label>
                  <label className="tickbox"><input type="checkbox" checked={f.share_parents} onChange={(e) => set({ ...f, share_parents: e.target.checked })} />{t("share_parents")}</label>
                  <div className="row wrap"><Act t={t} run={async () => { await api.saveReport(cid, uid, f); set({ ...f, comment: "" }); setSaved(true); await reload(); }}>{t("rep_save")}</Act>{saved && <span role="status" className="muted">{t("saved")}</span>}</div>
                </div>
              </form>
              {r.saved.length > 0 && <section className="no-print"><h2>{t("rep_saved")}</h2><ul className="list">{r.saved.map((x) => (
                <li key={x.id}><div className="row between top"><b>{day(x.at, lang)}</b><Act t={t} kind="link tight danger" ask={t("sure_q")} run={async () => { await api.deleteReport(x.id); await reload(); }}>{t("remove")}</Act></div>
                  <small>{[x.share_student && t("rep_shared_s"), x.share_parents && t("rep_shared_p")].filter(Boolean).join(" · ") || t("rep_private")}</small>
                  {x.comment && <p dir="auto" className="pre">{x.comment}</p>}</li>
              ))}</ul></section>}
            </div>
          </div>
        </>
      )}
    </main>
  );
}

/** For a parent: what the child's teachers shared. */
export const SharedReports = ({ list, t, lang }: { list: SharedReport[]; t: T; lang: Lang }) => (
  <section>
    <h2>{t("teacher_reports")}</h2>
    <ul className="list">{list.map((r) => (
      <li key={r.id}>
        <b>{r.subject_name}</b> <small>{t("rep_by", { t: r.teacher_name })} · {day(r.at, lang)}</small>
        {r.comment && <p dir="auto" className="pre">{r.comment}</p>}
        <details><summary>{t("details")}</summary><ReportView d={r.data} t={t} lang={lang} /></details>
      </li>
    ))}</ul>
  </section>
);
