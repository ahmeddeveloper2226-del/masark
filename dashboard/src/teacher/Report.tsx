import { useState } from "react";
import { day, type Key, type Lang, type T } from "../i18n";
import { Band, Box, ErrorBox, Loading, Meta, Meter, StatusTag } from "../ui";
import type { ReportData } from "./api";
import { Act, Mistakes, num, pct, useLoad, type Ctx } from "./parts";

/** The numbers of one student in one subject. The teacher, the student's parents and the printer all see this. */
export function ReportView({ d, t, lang }: { d: ReportData; t: T; lang: Lang }) {
  return (
    <div className="report">
      <dl className="tiles">
        <div><dt>{t("col_level")}</dt><dd>{pct(d.level)}</dd></div>
        <div><dt>{t("avg_recent")}</dt><dd>{pct(d.recent)}</dd>{d.change != null && <small>{t("vs_before", { n: `${d.change > 0 ? "+" : d.change < 0 ? "−" : ""}${Math.abs(Math.round(d.change * 100))}%` })}</small>}</div>
        {d.given != null && d.given > 0 && <div><dt>{t("homework")}</dt><dd dir="ltr">{d.given - (d.missing ?? 0)}/{d.given}</dd><small>{t("rep_work", { a: d.given - (d.missing ?? 0), b: d.given })}</small></div>}
      </dl>
      {d.topics.length > 0 && <Box title={t("rep_topics")} icon="work" flush><ul className="list">{d.topics.map((x, i) => (
        <li key={i}><div className="row between top"><b>{x.name}</b><StatusTag status={x.status} t={t} /></div>
          <div className="row meter-row"><Meter rate value={x.estimate ?? 0} label={x.name} /><span className="num">{pct(x.estimate)}</span></div>
          {x.first != null && x.estimate != null && Math.abs(x.first - x.estimate) >= 0.05 && <small>{t("rep_first", { n: pct(x.first) })}</small>}</li>
      ))}</ul></Box>}
      {d.sessions.length > 0 && <Box title={t("rep_sessions")} icon="sessions" flush><ul className="list">{d.sessions.map((x, i) => (
        <li key={i}><div className="row between top"><b>{x.topic}</b><span className="num">{pct(x.score)}</span></div>
          <Meta items={[t(`ty_${x.type}`), day(x.at, lang), x.before != null && x.after != null && `${t("before")} ${pct(x.before)}`, x.before != null && x.after != null && `${t("after")} ${pct(x.after)}`]} /></li>
      ))}</ul></Box>}
      {d.results.length > 0 && <Box title={t("rep_results")} icon="exam" flush><ul className="list">{d.results.map((x, i) => (
        <li key={i}><div className="row between top"><span><b><bdi>{x.title || t(`kind_${x.kind}` as Key)}</bdi></b></span><span className="num" dir="ltr">{x.marks != null && x.max_marks != null ? `${num(x.marks)}/${num(x.max_marks)}` : pct(x.score)}</span></div>
          <Meta items={[t(`kind_${x.kind}` as Key), t(`src_${x.source}` as Key), day(x.at, lang)]} /></li>
      ))}</ul></Box>}
      {d.mistakes.length > 0 && <Box title={t("rep_mistakes")} icon="exam"><Mistakes list={d.mistakes} t={t} /></Box>}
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
      <Band back={{ href: `#/c/${cid}/students`, text: t("back_class") }} title={r ? t("rep_title", { name: r.name }) : "…"}><button className="btn sm no-print" onClick={() => print()}>{t("rep_print")}</button></Band>
      {error ? <ErrorBox t={t} error={error} retry={reload} /> : !r ? <Loading t={t} /> : (
        <>
          <div className="cols">
            <ReportView d={r.data} t={t} lang={lang} />
            <div>
              <Box title={t("rep_comment")} icon="pen"><form onSubmit={(e) => e.preventDefault()}>
                <label><span className="sr">{t("rep_comment")}</span><textarea dir="auto" rows={5} maxLength={2000} placeholder={t("rep_comment_ph")} value={f.comment} onChange={(e) => { setSaved(false); set({ ...f, comment: e.target.value }); }} /></label>
                <div className="no-print">
                  <label className="tickbox"><input type="checkbox" checked={f.share_student} onChange={(e) => set({ ...f, share_student: e.target.checked })} />{t("share_student")}</label>
                  <label className="tickbox"><input type="checkbox" checked={f.share_parents} onChange={(e) => set({ ...f, share_parents: e.target.checked })} />{t("share_parents")}</label>
                  <div className="row wrap"><Act t={t} run={async () => { await api.saveReport(cid, uid, f); set({ ...f, comment: "" }); setSaved(true); await reload(); }}>{t("rep_save")}</Act>{saved && <span role="status" className="muted">{t("saved")}</span>}</div>
                </div>
              </form></Box>
              {r.saved.length > 0 && <Box className="no-print" title={t("rep_saved")} icon="file" flush><ul className="list">{r.saved.map((x) => (
                <li key={x.id}><div className="row between top"><b>{day(x.at, lang)}</b><Act t={t} kind="btn sm ghost danger" ask={t("sure_q")} run={async () => { await api.deleteReport(x.id); await reload(); }}>{t("remove")}</Act></div>
                  <Meta items={x.share_student || x.share_parents ? [x.share_student && t("rep_shared_s"), x.share_parents && t("rep_shared_p")] : [t("rep_private")]} />
                  {x.comment && <p dir="auto" className="pre">{x.comment}</p>}</li>
              ))}</ul></Box>}
            </div>
          </div>
        </>
      )}
    </main>
  );
}
