import { useState } from "react";
import { day, gradeName, type Key, type Lang, type T } from "../i18n";
import { Band, Box, ErrorBox, Facts, Loading, Meta, Meter, WithNav } from "../ui";
import { Avatar, PeopleGrid, Hero, InBand, Ring, Spread } from "../visual";
import { Act, Empty, pct, useLoad } from "../teacher/parts";
import type { Me, Overview, Period, SchoolApi } from "./api";
import { Actions, Trainings } from "./Act";
import { People } from "./People";

export interface SCtx { api: SchoolApi; t: T; lang: Lang; me: Me }
export const sgo = (path: string) => { location.hash = path; };

/** How much an average moved: sign and number, the colour only helps. */
const Change = ({ v }: { v: number | null | undefined }) => (v == null ? null : <small dir="ltr" className={v > 0 ? "up" : v < 0 ? "down" : ""}>{v > 0 ? "▲" : v < 0 ? "▼" : "•"} {Math.abs(Math.round(v * 100))}</small>);

/** #/school/<tab>/<id> */
export function SchoolPage({ ctx, tab = "overview", id, extra }: { ctx: SCtx; tab?: string; id?: string; extra?: string }) {
  const { t, me } = ctx;
  if (me.paused) return <><Band title={<bdi>{me.name}</bdi>} /><Empty title={t("sc_paused")} text={t("sc_paused_text")} /></>;
  const on = tab === "class" ? "overview" : (["overview", "people", "act", "train"] as const).find((k) => k === tab) ?? "overview";
  const icon = { overview: "overview", people: "students", act: "sessions", train: "train" } as const;
  return (
    <>
      <Band title={<bdi>{me.name}</bdi>} sub={<Facts items={[[t("l_role"), t(`sc_role_${me.role}`)]]} />} />
      {me.role === "teacher" ? <Empty title={t("sc_your_school")} text={t("sc_role_teacher")} /> : (
        <WithNav label={t("sc_title")} on={on} items={(["overview", "people", "act", "train"] as const).map((k) => ({ id: k, href: `#/school/${k}`, icon: icon[k], text: t(`sc_tab_${k}`) }))}>
          {tab === "class" && id ? <ClassView ctx={ctx} id={id} />
            : tab === "people" ? <People ctx={ctx} />
            : tab === "act" ? <Actions ctx={ctx} id={id} extra={extra} />
            : tab === "train" ? <Trainings ctx={ctx} id={id} extra={extra} />
            : <OverviewPage ctx={ctx} />}
        </WithNav>
      )}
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
      <InBand><div className="toolbar">
        <div className="chips no-print">{(["week", "month", "term"] as const).map((p) => <button key={p} className="chip" aria-pressed={period === p} onClick={() => { setPeriod(p); setOn(undefined); }}>{t(`sc_${p}`)}</button>)}</div>
        {o && <span className="when"><button className="btn sm ghost no-print" onClick={() => setOn(shift(o.start, period, -1))}>{t("sc_prev")}</button>
          <span><b>{day(o.start, lang)} – {day(o.end, lang)}</b>{o.running && <small>{t("sc_running")}</small>}</span>
          <button className="btn sm ghost no-print" disabled={o.running} onClick={() => setOn(shift(o.start, period, 1))}>{t("sc_next")}</button></span>}
        <button className="btn sm no-print" onClick={() => print()}>{t("sc_print")}</button>
      </div></InBand>
      {error ? <ErrorBox t={t} error={error} retry={reload} /> : !o ? <Loading t={t} /> : o.totals.classes === 0 ? <Empty title={t("sc_empty")} text={t("sc_empty_text")} /> : <Body ctx={ctx} o={o} />}
    </>
  );
}

function Body({ ctx, o }: { ctx: SCtx; o: Overview }) {
  const { t, lang, me } = ctx;
  const x = o.totals;
  return (
    <>
      <InBand><Hero title={t("sc_trend")} numbers={[
        { label: t("sc_average"), value: pct(x.average), note: x.before != null ? t("sc_before", { n: pct(x.before) }) : `${x.results} ${t("sc_results")}` },
        { label: t("sc_need_help"), value: x.need_help, note: t("of_students", { n: x.students }) },
        { label: t("sc_classes"), value: x.classes, note: `${t("sc_teachers")}: ${x.teachers}` },
        { label: t("sc_handed"), value: x.given ? pct(x.handed / x.given) : "—", note: x.given > 0 && <bdi dir="ltr">{x.handed}/{x.given}</bdi> },
      ]} stops={o.trend.map((p) => ({ id: p.start, name: `${Number(p.start.slice(8))}/${Number(p.start.slice(5, 7))}`, value: p.average, tip: `${day(p.start, lang)}: ${pct(p.average)} (${p.results} ${t("sc_results")})` }))} /></InBand>
      {x.results === 0 && <p className="note">{t("sc_no_data")}</p>}
      <Box title={t("sc_compare_classes")} icon="classes" flush>
        <div className="table-wrap"><table className="stack-table">
          <thead><tr><th>{t("sc_class_page")}</th><th>{t("sc_teachers")}</th><th>{t("sc_students")}</th><th>{t("sc_average")}</th><th>{t("sc_handed")}</th><th>{t("sc_need_help")}</th></tr></thead>
          <tbody>{o.classes.map((c) => (
            <tr key={c.id}>
              <th scope="row"><a href={`#/school/class/${c.id}`}><bdi>{c.name}</bdi></a><Meta items={[c.subject, gradeName(c.grade, lang, t)]} />{c.attention && <span className="tag st-weak">{t("sc_attention")}</span>}</th>
              <td data-l={t("sc_teachers")}><bdi>{c.teacher}</bdi></td><td className="num" data-l={t("sc_students")}><bdi dir="ltr">{c.active}/{c.students}</bdi></td>
              <td data-l={t("sc_average")}><span className="with-ring"><Ring value={c.average} label={t("sc_average")} /><Change v={c.change} /></span></td>
              <td className="num" data-l={t("sc_handed")}>{c.given ? pct(c.handed / c.given) : "—"}</td><td className="num" data-l={t("sc_need_help")}>{c.weak_students}</td>
            </tr>
          ))}</tbody>
        </table></div>
      </Box>
      <Box title={t("sc_who_needs")} icon="students" flush>
        {o.need_help.length === 0 ? <p className="muted">—</p> : (
          <PeopleGrid t={t}>{o.need_help.map((h) => (
            <li key={h.student + h.class_id} className="row">
              <Avatar name={h.name} /><span className="grow"><a className="plain" href={`#/school/class/${h.class_id}`}><b><bdi>{h.name}</bdi></b></a><Meta items={[h.class, h.subject]} /><span className="chips small-chips">{h.reasons.map((r) => <span key={r} className="tag st-weak">{t(`need_${r}` as Key)}</span>)}</span></span><Ring value={h.average} label={t("l_average")} />
            </li>
          ))}</PeopleGrid>
        )}
      </Box>
      <div className="cols even">
        <Box title={t("sc_hard_topics")} icon="work" flush>
          {o.topics.length === 0 ? <p className="muted">{t("sc_no_data")}</p> : (
            <ul className="list">{o.topics.map((p) => (
              <li key={p.topic_id}>
                <div className="row between top"><b>{p.name}</b><small>{p.subject}</small></div>
                <div className="row meter-row"><Meter rate value={p.average} label={p.name} /><span className="num">{pct(p.average)}</span></div>
                <Facts items={[[t("l_weak"), <bdi dir="ltr">{p.weak}/{p.students}</bdi>], [t("l_classes"), p.classes], !!p.mistake && [t("l_mistake"), t(`mis_${p.mistake}` as Key)]]} />
                <div className="row wrap no-print">
                  <a className="btn sm ghost" href={`#/school/act/new/${p.subject_slug}:${p.topic_id}`}>{t("sc_act_on")}</a>
                  <a className="btn sm ghost" href={`#/school/train/new/${p.subject_slug}:${p.topic_id}`}>{t("sc_train_on")}</a>
                </div>
              </li>
            ))}</ul>
          )}
        </Box>
        <Box title={t("sc_subjects")} icon="period" flush>
          <ul className="list">{o.subjects.map((s) => (
            <li key={s.subject_slug}>
              <div className="row between"><b>{s.name}</b><span className="with-ring"><Change v={s.change} /><Ring value={s.average} label={t("sc_average")} /></span></div>
              <Facts items={[[t("sc_classes"), s.classes], [t("sc_students"), s.students], s.hard.length > 0 && [t("l_hardest"), s.hard.join(lang === "ar" ? "، " : ", ")], !!s.mistakes[0] && [t("l_mistake"), t(`mis_${s.mistakes[0].mistake}` as Key)]]} />
            </li>
          ))}</ul>
        </Box>
      </div>
      {(me.role === "admin" || me.role === "head") && o.teachers.length > 0 && (
        <Box title={t("sc_teachers")} note={t("sc_teachers_note")} icon="train" flush>
          <div className="table-wrap"><table className="stack-table">
            <thead><tr><th>{t("sc_teachers")}</th><th>{t("sc_classes")}</th><th>{t("sc_students")}</th><th>{t("sc_average")}</th></tr></thead>
            <tbody>{o.teachers.map((p) => (
              <tr key={p.uid}><th scope="row"><div className="with-face"><Avatar name={p.name} /><div><bdi>{p.name}</bdi><small>{p.subjects.join("، ")}</small></div></div></th><td className="num" data-l={t("sc_classes")}>{p.classes}</td><td className="num" data-l={t("sc_students")}>{p.students}</td>
                <td data-l={t("sc_average")}><span className="with-ring"><Ring value={p.average} label={t("sc_average")} /><Change v={p.change} /></span></td></tr>
            ))}</tbody>
          </table></div>
        </Box>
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
      <Box title={<bdi>{c.name}</bdi>} icon="classes" actions={<a className="btn sm ghost" href="#/school/overview">{t("sc_back")}</a>}>
        <Facts items={[[t("l_teachers"), <bdi>{c.teacher}</bdi>], [t("l_students"), c.overview.students.length]]} />
        <div className="row wrap">
          <a className="btn sm" href={`#/school/act/new/${c.subject_slug}:`}>{t("sc_act_on")}</a>
          {me.role === "admin" && <Act t={t} kind="btn sm ghost danger" ask={t("sc_take_out_q")} run={async () => { await api.takeOut(id); sgo("/school/overview"); }}>{t("sc_take_out")}</Act>}
        </div>
      </Box>
      <Box title={t("v_spread")} note={t("v_spread_note")} icon="overview"><Spread t={t} people={c.overview.students.map((s) => ({ id: s.student, name: s.name, level: s.level }))} /></Box>
      <Box title={t("sc_students")} icon="students" flush><div className="table-wrap"><table className="stack-table">
        <thead><tr><th>{t("sc_students")}</th><th>{t("sc_level")}</th><th>{t("sc_recent")}</th><th>{t("sc_need_help")}</th></tr></thead>
        <tbody>{c.overview.students.map((s) => (
          <tr key={s.student}><th scope="row"><div className="with-face"><Avatar name={s.name} /><bdi>{s.name}</bdi></div></th><td data-l={t("sc_level")}><Ring value={s.level} label={t("sc_level")} /></td><td className="num" data-l={t("sc_recent")}>{pct(s.recent)} <Change v={s.change} /></td>
            <td className="wide">{(s.reasons ?? (s as unknown as { needs_help: string[] }).needs_help ?? []).map((r) => <span key={r} className="tag st-weak">{t(`need_${r}` as Key)}</span>)}</td></tr>
        ))}</tbody>
      </table></div></Box>
    </>
  );
}
