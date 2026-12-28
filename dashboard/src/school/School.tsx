import { useState } from "react";
import { day, gradeName, type Key, type Lang, type T } from "../i18n";
import { ErrorBox, Loading, Meter } from "../ui";
import { Act, Empty, pct, useLoad } from "../teacher/parts";
import type { Me, Overview, Period, SchoolApi } from "./api";
import { Actions, Trainings } from "./Act";
import { People } from "./People";

export interface SCtx { api: SchoolApi; t: T; lang: Lang; me: Me }
export const sgo = (path: string) => { location.hash = path; };

const change = (v: number | null | undefined) => (v == null ? "" : `${v > 0 ? "▲" : v < 0 ? "▼" : "•"} ${Math.abs(Math.round(v * 100))}`);

/** #/school/<tab>/<id> */
export function SchoolPage({ ctx, tab = "overview", id, extra }: { ctx: SCtx; tab?: string; id?: string; extra?: string }) {
  const { t, me } = ctx;
  if (me.paused) return <><div className="head"><h1><bdi>{me.name}</bdi></h1></div><Empty title={t("sc_paused")} text={t("sc_paused_text")} /></>;
  const tabs = me.role === "teacher" ? [] : (["overview", "people", "act", "train"] as const);
  return (
    <>
      <div className="head">
        <div className="grow"><h1><bdi>{me.name}</bdi></h1><p className="muted">{t(`sc_role_${me.role}`)}</p></div>
      </div>
      {tabs.length > 0 && (
        <nav className="tabs no-print" aria-label={t("sc_title")}>
          {tabs.map((k) => <a key={k} href={`#/school/${k}`} aria-current={tab === k ? "page" : undefined}>{t(`sc_tab_${k}` as Key)}</a>)}
        </nav>
      )}
      {me.role === "teacher" ? <Empty title={t("sc_your_school")} text={t("sc_role_teacher")} />
        : tab === "class" && id ? <ClassView ctx={ctx} id={id} />
        : tab === "people" ? <People ctx={ctx} />
        : tab === "act" ? <Actions ctx={ctx} id={id} extra={extra} />
        : tab === "train" ? <Trainings ctx={ctx} id={id} extra={extra} />
        : <OverviewPage ctx={ctx} />}
    </>
  );
}

function shift(on: string, period: Period, by: number): string {
  const d = new Date(`${on}T12:00:00`);
  if (period === "week") d.setDate(d.getDate() + 7 * by);
  else d.setMonth(d.getMonth() + (period === "term" ? 3 : 1) * by);
  return d.toISOString().slice(0, 10);
}

function OverviewPage({ ctx }: { ctx: SCtx }) {
  const { api, t, lang } = ctx;
  const [period, setPeriod] = useState<Period>("month");
  const [on, setOn] = useState<string | undefined>(undefined);
  const { value: o, error, reload } = useLoad(() => api.overview(period, on), [api, period, on]);
  return (
    <>
      <div className="row between wrap no-print">
        <div className="chips">{(["week", "month", "term"] as const).map((p) => <button key={p} className="chip" aria-pressed={period === p} onClick={() => { setPeriod(p); setOn(undefined); }}>{t(`sc_${p}`)}</button>)}</div>
        <div className="row">
          {o && <button className="link" onClick={() => setOn(shift(o.start, period, -1))}>{t("sc_prev")}</button>}
          {o && !o.running && <button className="link" onClick={() => setOn(shift(o.start, period, 1))}>{t("sc_next")}</button>}
          <button className="btn ghost" onClick={() => print()}>{t("sc_print")}</button>
        </div>
      </div>
      {error ? <ErrorBox t={t} error={error} retry={reload} /> : !o ? <Loading t={t} /> : o.totals.classes === 0 ? <Empty title={t("sc_empty")} text={t("sc_empty_text")} /> : <Body ctx={ctx} o={o} />}
      {o && <p className="muted small">{day(o.start, lang)} – {day(o.end, lang)}{o.running ? ` · ${t("sc_running")}` : ""}</p>}
    </>
  );
}

function Body({ ctx, o }: { ctx: SCtx; o: Overview }) {
  const { t, lang, me } = ctx;
  const x = o.totals;
  const max = Math.max(...o.trend.map((p) => p.average ?? 0), 0.01);
  return (
    <>
      <dl className="tiles">
        <div><dt>{t("sc_average")}</dt><dd>{pct(x.average)}</dd><small>{x.before != null ? t("sc_before", { n: pct(x.before) }) : `${x.results} ${t("sc_results")}`}</small></div>
        <div><dt>{t("sc_students")}</dt><dd>{x.students}</dd><small>{t("sc_classes")}: {x.classes} · {t("sc_teachers")}: {x.teachers}</small></div>
        <div><dt>{t("sc_handed")}</dt><dd>{x.given ? pct(x.handed / x.given) : "—"}</dd><small>{x.handed}/{x.given}</small></div>
        <div><dt>{t("sc_need_help")}</dt><dd>{x.need_help}</dd></div>
      </dl>
      {x.results === 0 && <p className="note">{t("sc_no_data")}</p>}
      <section>
        <h2>{t("sc_trend")}</h2>
        <table className="trend">
          <tbody>{o.trend.map((p) => (
            <tr key={p.start}><th scope="row">{day(p.start, lang)}</th>
              <td className="grow-cell">{p.average != null && <Meter value={p.average / max} label={day(p.start, lang)} />}</td>
              <td className="num">{pct(p.average)}</td><td className="muted small">{p.results} {t("sc_results")}</td></tr>
          ))}</tbody>
        </table>
      </section>
      <section>
        <h2>{t("sc_compare_classes")}</h2>
        <div className="table-wrap"><table>
          <thead><tr><th>{t("sc_class_page")}</th><th>{t("sc_teachers")}</th><th>{t("sc_students")}</th><th>{t("sc_average")}</th><th>{t("sc_handed")}</th><th>{t("sc_need_help")}</th></tr></thead>
          <tbody>{o.classes.map((c) => (
            <tr key={c.id}>
              <th scope="row"><a href={`#/school/class/${c.id}`}><bdi>{c.name}</bdi></a><small>{c.subject} · {gradeName(c.grade, lang, t)}</small>{c.attention && <span className="tag st-weak">{t("sc_attention")}</span>}</th>
              <td><bdi>{c.teacher}</bdi></td><td className="num">{c.active}/{c.students}</td>
              <td className="num">{pct(c.average)} <small dir="ltr">{change(c.change)}</small></td>
              <td className="num">{c.given ? pct(c.handed / c.given) : "—"}</td><td className="num">{c.weak_students}</td>
            </tr>
          ))}</tbody>
        </table></div>
      </section>
      <div className="cols">
        <section>
          <h2>{t("sc_hard_topics")}</h2>
          {o.topics.length === 0 ? <p className="muted">{t("sc_no_data")}</p> : (
            <ul className="list">{o.topics.map((p) => (
              <li key={p.topic_id}>
                <div className="row between"><b>{p.name}</b><span className="num">{pct(p.average)}</span></div>
                <small>{[p.subject, t("sc_topic_weak", { a: p.weak, b: p.students, c: p.classes }), p.mistake && t("sc_mistake", { m: t(`mis_${p.mistake}` as Key) })].filter(Boolean).join(" · ")}</small>
                <div className="row wrap no-print">
                  <a className="link tight" href={`#/school/act/new/${p.subject_slug}:${p.topic_id}`}>{t("sc_act_on")}</a>
                  <a className="link tight" href={`#/school/train/new/${p.subject_slug}:${p.topic_id}`}>{t("sc_train_on")}</a>
                </div>
              </li>
            ))}</ul>
          )}
        </section>
        <section>
          <h2>{t("sc_who_needs")}</h2>
          {o.need_help.length === 0 ? <p className="muted">—</p> : (
            <ul className="list">{o.need_help.map((h) => (
              <li key={h.student + h.class_id}>
                <a href={`#/school/class/${h.class_id}`}><b><bdi>{h.name}</bdi></b></a> <small>{h.class} · {h.subject} · {pct(h.average)}</small>
                <div className="chips">{h.reasons.map((r) => <span key={r} className="tag st-weak">{t(`need_${r}` as Key)}</span>)}</div>
              </li>
            ))}</ul>
          )}
        </section>
      </div>
      <section>
        <h2>{t("sc_subjects")}</h2>
        <ul className="list">{o.subjects.map((s) => (
          <li key={s.subject_slug}>
            <div className="row between"><b>{s.name}</b><span className="num">{pct(s.average)} <small dir="ltr">{change(s.change)}</small></span></div>
            <small>{[`${t("sc_classes")}: ${s.classes}`, `${t("sc_students")}: ${s.students}`, s.hard.length > 0 && s.hard.join("، "),
              s.mistakes[0] && t("sc_mistake", { m: t(`mis_${s.mistakes[0].mistake}` as Key) })].filter(Boolean).join(" · ")}</small>
          </li>
        ))}</ul>
      </section>
      {(me.role === "admin" || me.role === "head") && o.teachers.length > 0 && (
        <section>
          <h2>{t("sc_teachers")}</h2>
          <p className="note">{t("sc_teachers_note")}</p>
          <div className="table-wrap"><table>
            <thead><tr><th>{t("sc_teachers")}</th><th>{t("sc_classes")}</th><th>{t("sc_students")}</th><th>{t("sc_average")}</th></tr></thead>
            <tbody>{o.teachers.map((p) => (
              <tr key={p.uid}><th scope="row"><bdi>{p.name}</bdi><small>{p.subjects.join("، ")}</small></th><td className="num">{p.classes}</td><td className="num">{p.students}</td>
                <td className="num">{pct(p.average)} <small dir="ltr">{change(p.change)}</small></td></tr>
            ))}</tbody>
          </table></div>
        </section>
      )}
    </>
  );
}

function ClassView({ ctx, id }: { ctx: SCtx; id: string }) {
  const { api, t, me } = ctx;
  const { value: c, error, reload } = useLoad(() => api.oneClass(id), [api, id]);
  if (error) return <ErrorBox t={t} error={error} retry={reload} />;
  if (!c) return <Loading t={t} />;
  return (
    <>
      <a className="link tight" href="#/school/overview">{t("sc_back")}</a>
      <h2><bdi>{c.name}</bdi> <small className="muted"><bdi>{c.teacher}</bdi></small></h2>
      <div className="table-wrap"><table>
        <thead><tr><th>{t("sc_students")}</th><th>{t("sc_level")}</th><th>{t("sc_recent")}</th><th>{t("sc_need_help")}</th></tr></thead>
        <tbody>{c.overview.students.map((s) => (
          <tr key={s.student}><th scope="row"><bdi>{s.name}</bdi></th><td className="num">{pct(s.level)}</td><td className="num">{pct(s.recent)} <small dir="ltr">{change(s.change)}</small></td>
            <td>{(s.reasons ?? (s as unknown as { needs_help: string[] }).needs_help ?? []).map((r) => <span key={r} className="tag st-weak">{t(`need_${r}` as Key)}</span>)}</td></tr>
        ))}</tbody>
      </table></div>
      <div className="row wrap">
        <a className="btn" href={`#/school/act/new/${c.subject_slug}:`}>{t("sc_act_on")}</a>
        {me.role === "admin" && <Act t={t} kind="link danger" ask={t("sc_take_out_q")} run={async () => { await api.takeOut(id); sgo("/school/overview"); }}>{t("sc_take_out")}</Act>}
      </div>
    </>
  );
}
