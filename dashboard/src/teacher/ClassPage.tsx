import { useState } from "react";
import { day, gradeName, type Key } from "../i18n";
import { Band, Box, ErrorBox, Facts, Loading, Meta, Meter, WithNav, type IconName } from "../ui";
import type { ClassData, Lecture, Overview, StudentRow } from "./api";
import { Community } from "./Community";
import { go, GradeSelect, LangSelect, TeacherId } from "./Home";
import { Messages } from "./Messages";
import { Assistants } from "./Orders";
import { Partner } from "./Partner";
import { ClassSchool } from "../school/Teacher";
import { useMySchool } from "../school/useMySchool";
import { Period } from "./Period";
import { Act, Days, Empty, pct, Topics, useLoad, type Ctx } from "./parts";
import { Sessions } from "./Sessions";
import { WorkList } from "./Work";

const TABS = ["overview", "students", "work", "sessions", "period", "community", "messages", "settings"] as const;
type Tab = (typeof TABS)[number];
const ICON: Record<Tab, IconName> = { overview: "overview", students: "students", work: "work", sessions: "sessions", period: "period", community: "community", messages: "messages", settings: "settings" };

export function ClassPage({ ctx, id, tab: wanted, extra }: { ctx: Ctx; id: string; tab?: string; extra?: string }) {
  const { api, t, lang } = ctx;
  const { value: cls, error, reload } = useLoad(() => api.class(id), [api, id]);
  const tab: Tab = TABS.includes(wanted as Tab) ? (wanted as Tab) : "overview";
  const unread = cls?.members.reduce((n, m) => n + m.unread, 0) ?? 0;
  return (
    <main className="page">
      <Band back={{ href: "#/", text: t("all_classes") }} title={cls ? <bdi>{cls.name}</bdi> : "…"}
        sub={cls && <Facts items={[[t("l_subject"), cls.subject_name], [t("l_year"), gradeName(cls.grade, lang, t)], [t("l_students"), cls.members.length], !!cls.school && [t("l_school"), <bdi>{cls.school}</bdi>]]} />} />
      {error ? (error.status === 404 ? <p className="empty">{t("class_gone")}</p> : <ErrorBox t={t} error={error} retry={reload} />) : !cls ? <Loading t={t} /> : (
        <WithNav label={t("l_sections")} on={tab} items={TABS.map((x) => ({ id: x, href: `#/c/${id}/${x}`, icon: ICON[x], text: t(`tab_${x}` as Key), count: x === "messages" ? unread : 0 }))}>
          {tab === "overview" && <OverviewTab ctx={ctx} cls={cls} />}
          {tab === "students" && <Students ctx={ctx} cls={cls} reload={reload} />}
          {tab === "work" && <WorkList ctx={ctx} cls={cls} />}
          {tab === "sessions" && <Sessions ctx={ctx} cls={cls} extra={extra} />}
          {tab === "period" && <Period ctx={ctx} cls={cls} />}
          {tab === "community" && <Community ctx={ctx} cls={cls} />}
          {tab === "messages" && <Messages ctx={ctx} cls={cls} with={extra} read={reload} />}
          {tab === "settings" && <Settings ctx={ctx} cls={cls} reload={reload} />}
        </WithNav>
      )}
    </main>
  );
}

// ---------------------------------------------------------------- overview
function OverviewTab({ ctx, cls }: { ctx: Ctx; cls: ClassData }) {
  const { api, t, lang } = ctx;
  const { value: o, setValue, error, reload } = useLoad(() => api.overview(cls.id), [api, cls.id]);
  if (cls.members.length === 0) return <Empty title={t("empty_class")} text={t("empty_class_text", { code: cls.code })} />;
  if (error) return <ErrorBox t={t} error={error} retry={reload} />;
  if (!o) return <Loading t={t} />;
  if (o.summary.with_results === 0 && o.weeks.every((w) => !w.results))
    return <Empty title={t("empty_results")} text={t("empty_results_text")}><a className="btn" href={`#/c/${cls.id}/work`}>{t("new_homework")}</a></Empty>;
  // the questions are written first: no empty homework is left behind when the AI is busy
  const homeworkOn = (topic: { topic_id: string; name: string }) => async () => {
    const questions = await api.writeQuestions(cls.id, { kind: "homework", topics: [topic.topic_id], counts: { choice: 3, short: 2, long: 1 }, use_mistakes: true });
    const work = await api.newWork(cls.id, "homework", t("homework_on", { n: topic.name }));
    await api.saveWork(work.id, { questions });
    go(`/w/${work.id}`);
  };
  const s = o.summary, help = o.students.filter((x) => x.needs_help.length > 0);
  return (
    <>
      <dl className="tiles">
        <div><dt>{t("avg_level")}</dt><dd>{pct(s.level)}</dd></div>
        <div><dt>{t("avg_recent")}</dt><dd>{pct(s.recent)}</dd>{s.change != null && <small>{t("vs_before", { n: signed(s.change) })}</small>}</div>
        <div><dt>{t("help_n")}</dt><dd>{s.needs_help}</dd><small>{t("of_students", { n: s.students })}</small></div>
        {o.sessions.compared > 0 && <div><dt>{t("sessions_helped")}</dt><dd>{o.sessions.improved}</dd><small>{t("sessions_helped_of", { n: o.sessions.compared })}</small></div>}
      </dl>
      <div className="cols">
        <div>
          <Box title={t("who_needs")} icon="students" flush>
            {help.length === 0 && <p className="muted">{t("nobody_needs")}</p>}
            <ul className="list">{help.map((x) => (
              <li key={x.student} className="row between wrap">
                <span className="grow"><a className="plain" href={`#/c/${cls.id}/report/${encodeURIComponent(x.student)}`}><b><bdi>{x.name}</bdi></b></a>
                  <span className="chips small-chips">{x.needs_help.map((r) => <span key={r} className="tag st-weak">{t(`need_${r}`)}</span>)}</span></span>
                <Facts items={[[t("l_level"), <span className="num">{pct(x.level)}</span>]]} />
              </li>
            ))}</ul>
          </Box>
          <Box title={t("hard_topics")} note={t("hard_topics_note")} icon="work" flush>
            <ul className="list">{o.topics.slice(0, 12).map((x) => (
              <li key={x.topic_id}>
                <div className="row between top"><b>{x.name}</b><small>{t("weak_of", { a: x.weak, b: x.students })}</small></div>
                <div className="row meter-row"><Meter value={x.average} label={x.name} /><span className="num">{pct(x.average)}</span></div>
                {x.weak > 0 && <div className="row wrap"><a className="btn sm ghost" href={`#/c/${cls.id}/sessions/new:${encodeURIComponent(x.topic_id)}`}>{t("make_session")}</a>
                  <Act t={t} kind="btn sm ghost" run={homeworkOn(x)}>{t("make_homework")}</Act></div>}
              </li>
            ))}</ul>
          </Box>
        </div>
        <div>
          <Box title={t("trend")} icon="overview"><Weeks weeks={o.weeks} ctx={ctx} /></Box>
          <Box title={t("common_mistakes")} icon="exam" flush>
            {o.mistakes.length === 0 && <p className="muted">—</p>}
            <ul className="list">{o.mistakes.map((m) => (
              <li key={m.topic_id + m.mistake}><b>{m.name}</b><Meta items={[t(`mis_${m.mistake}` as Key), t("mistake_row", { c: m.count, s: m.students })]} /></li>
            ))}</ul>
          </Box>
          <p className="small row between">{t("as_of", { t: new Date(o.at).toLocaleTimeString(lang === "ar" ? "ar-EG-u-nu-latn" : "en-GB", { hour: "numeric", minute: "2-digit" }) })}
            <Act t={t} kind="btn sm ghost" run={async () => setValue(await api.overview(cls.id, true))}>{t("refresh")}</Act></p>
        </div>
      </div>
    </>
  );
}

const signed = (v: number) => `\u2066${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(Math.round(v * 100))}%\u2069`; // the sign stays on its left in Arabic

/** One bar a week, the value written on it; a week without results stays empty, never a zero. */
export function Weeks({ weeks, ctx: { t, lang } }: { weeks: Overview["weeks"]; ctx: Pick<Ctx, "t" | "lang"> }) {
  return (
    <ol className="weeks" dir="ltr">
      {weeks.map((w) => {
        const label = `${day(w.week, lang)}: ${w.average == null ? t("no_results_week") : pct(w.average)}`;
        return (
          <li key={w.week} title={label} tabIndex={0} aria-label={label}>
            <span className="plot">{w.average != null && <i style={{ blockSize: `${Math.max(2, w.average * 100)}%` }}><b>{Math.round(w.average * 100)}</b></i>}</span>
            <time dateTime={w.week}>{`${Number(w.week.slice(8))}/${Number(w.week.slice(5, 7))}`}</time>
          </li>
        );
      })}
    </ol>
  );
}

// ---------------------------------------------------------------- students
function Students({ ctx, cls, reload }: { ctx: Ctx; cls: ClassData; reload: () => void }) {
  const { api, t } = ctx;
  const { value: o } = useLoad(() => (cls.members.length ? api.overview(cls.id) : Promise.resolve(null)), [api, cls.id, cls.members.length]);
  const [byName, setByName] = useState(false);
  const [group, setGroup] = useState("");
  const numbers = new Map<string, StudentRow>((o?.students ?? []).map((s) => [s.student, s]));
  const order = new Map((o?.students ?? []).map((s, i) => [s.student, i]));
  const rows = byName || !o ? cls.members : [...cls.members].sort((a, b) => (order.get(a.student) ?? 999) - (order.get(b.student) ?? 999));
  const saveGroups = async (groups: object[]) => { await api.editClass(cls.id, { groups }); reload(); };
  return (
    <>
      <Box><TeacherId code={cls.code} t={t} /></Box>
      {cls.members.length > 0 && (
        <Box title={t("tab_students")} icon="students" flush actions={<button className="btn sm ghost" onClick={() => setByName(!byName)}>{t(byName ? "sort_need" : "sort_name")}</button>}>
          <div className="table-wrap">
            <table className="stack-table">
              <thead><tr><th>{t("col_name")}</th><th>{t("col_level")}</th><th>{t("col_change")}</th><th>{t("col_work")}</th><th>{t("col_group")}</th><th /></tr></thead>
              <tbody>{rows.map((m) => {
                const n = numbers.get(m.student);
                return (
                  <tr key={m.student}>
                    <th scope="row"><a className="plain" href={`#/s/${encodeURIComponent(m.student)}`}><bdi>{m.name}</bdi></a>
                      {n && n.needs_help.length > 0 && <span className="chips small-chips">{n.needs_help.map((r) => <span key={r} className="tag st-weak">{t(`need_${r}`)}</span>)}</span>}</th>
                    <td className="num" data-l={t("col_level")}>{pct(n?.level)}</td>
                    <td data-l={t("col_change")}>{n?.change == null ? "—" : <span className={n.change <= -0.05 ? "warn" : ""}>{signed(n.change)} {t(n.change >= 0.05 ? "up" : n.change <= -0.05 ? "down" : "same")}</span>}</td>
                    <td data-l={t("col_work")}><bdi dir="ltr">{n ? `${n.given - n.missing}/${n.given}` : "—"}</bdi></td>
                    <td data-l={t("col_group")}><select aria-label={`${t("col_group")}: ${m.name}`} value={m.group ?? ""} onChange={(e) => api.setGroup(cls.id, m.student, e.target.value || null).then(reload, () => alert(t("err_any")))}>
                      <option value="">{t("no_group")}</option>{cls.groups.map((g) => <option key={g.id} value={g.id}>{g.name}</option>)}</select></td>
                    <td className="row-actions">
                      <a className="btn sm ghost" href={`#/c/${cls.id}/report/${encodeURIComponent(m.student)}`}>{t("report")}</a>
                      <a className="btn sm ghost" href={`#/c/${cls.id}/messages/${encodeURIComponent(m.student)}`}>{t("message")}</a>
                      <Act t={t} kind="btn sm ghost danger" ask={t("take_out_q", { name: m.name })} run={async () => { await api.takeOut(cls.id, m.student); reload(); }}>{t("take_out")}</Act>
                    </td>
                  </tr>
                );
              })}</tbody>
            </table>
          </div>
        </Box>
      )}
      <Box title={t("groups")} icon="classes">
        <div className="chips">{cls.groups.map((g) => (
          <span key={g.id} className="chip still"><bdi>{g.name}</bdi> ({cls.members.filter((m) => m.group === g.id).length})
            <button type="button" aria-label={`${t("remove")} ${g.name}`} onClick={() => confirm(t("sure_q")) && saveGroups(cls.groups.filter((x) => x.id !== g.id)).catch(() => alert(t("err_any")))}>✕</button></span>
        ))}</div>
        <form className="inline" onSubmit={(e) => e.preventDefault()}>
          <input aria-label={t("group_name")} placeholder={t("group_name")} maxLength={40} value={group} onChange={(e) => setGroup(e.target.value)} />
          <Act t={t} kind="btn ghost" disabled={!group.trim()} run={async () => { await saveGroups([...cls.groups, { name: group.trim() }]); setGroup(""); }}>{t("add_group")}</Act>
        </form>
      </Box>
    </>
  );
}

// ---------------------------------------------------------------- schedule + settings
const blank = { type: "online", lecture_date: "", title: "", url: "", topic_ids: [] as string[] };

function Settings({ ctx, cls, reload }: { ctx: Ctx; cls: ClassData; reload: () => Promise<unknown> }) {
  const { api, t, lang } = ctx;
  const [open, setOpen] = useState<string | null>(null); // a lecture id, or "new"
  const [f, set] = useState(blank);
  const [c, setC] = useState({ name: cls.name, grade: cls.grade, lang: cls.lang as string, upload_days: cls.upload_days, offline_days: cls.offline_days, open: cls.open });
  const [saved, setSaved] = useState(false);
  const edit = (l: Lecture) => { setOpen(l.id); set({ type: l.type, lecture_date: l.lecture_date, title: l.title ?? "", url: l.url ?? "", topic_ids: l.topics.map((x) => x.id) }); };
  const form = (
    <form className="panel" onSubmit={(e) => e.preventDefault()}>
      <div className="chips">{(["online", "offline"] as const).map((x) => <button key={x} type="button" className="chip" aria-pressed={f.type === x} onClick={() => set({ ...f, type: x })}>{t(x)}</button>)}</div>
      <div className="fields">
        <label>{t("date")}<input type="date" value={f.lecture_date} onChange={(e) => set({ ...f, lecture_date: e.target.value })} /></label>
        <label>{t("lesson")}<input maxLength={120} value={f.title} onChange={(e) => set({ ...f, title: e.target.value })} /></label>
        {f.type === "online" && <label>{t("link")}<input dir="ltr" type="url" placeholder="https://" value={f.url} onChange={(e) => set({ ...f, url: e.target.value })} /></label>}
      </div>
      <Topics ctx={ctx} cls={cls} value={f.topic_ids} onChange={(topic_ids) => set({ ...f, topic_ids: topic_ids.slice(0, 5) })} />
      <div className="row wrap">
        <Act t={t} disabled={!f.lecture_date || (!!f.url && !/^https?:\/\//.test(f.url))} run={async () => {
          await api.saveLecture(cls.id, { ...f, title: f.title.trim() || null, url: f.url.trim() || null }, open === "new" ? undefined : open!);
          setOpen(null);
          await reload();
        }}>{t("save")}</Act>
        <button type="button" className="link" onClick={() => setOpen(null)}>{t("cancel")}</button>
      </div>
    </form>
  );
  return (
    <div className="cols even">
     <div>
      <Box title={t("schedule")} note={t("schedule_note")} icon="period" flush actions={open !== "new" && <button className="btn sm" onClick={() => { set(blank); setOpen("new"); }}>{t("add_lecture")}</button>}>
        {open === "new" && <div className="box-pad">{form}</div>}
        {cls.lectures.length === 0 && open !== "new" && <p className="muted">{t("no_lectures_yet")}</p>}
        <ul className="list">{[...cls.lectures].reverse().map((l) => (
          <li key={l.id}>{open === l.id ? form : (
            <>
              <div className="row between top"><span className="grow"><b><bdi>{l.title || day(l.lecture_date, lang, true)}</bdi></b><Meta items={[l.title && day(l.lecture_date, lang, true), t(l.type)]} /></span>
                <span className="row"><button className="btn sm ghost" onClick={() => edit(l)}>{t("edit")}</button>
                  <Act t={t} kind="btn sm ghost danger" ask={t("remove_lecture_q")} run={async () => { await api.deleteLecture(cls.id, l.id); await reload(); }}>{t("remove")}</Act></span></div>
              {l.topics.length > 0 && <div className="chips small-chips">{l.topics.map((x) => <span key={x.id} className="tag">{x.name}</span>)}</div>}
            </>
          )}</li>
        ))}</ul>
      </Box>
      <Partner ctx={ctx} cls={cls} />
      <Assistants ctx={ctx} cls={cls} />
     </div>
     <div>
      <Box title={t("settings")} icon="settings">
        <form onSubmit={(e) => e.preventDefault()} onChange={() => setSaved(false)}>
          <label>{t("class_name")}<input maxLength={60} value={c.name} onChange={(e) => setC({ ...c, name: e.target.value })} /></label>
          <label>{t("grade")}<GradeSelect value={c.grade} onChange={(grade) => setC({ ...c, grade })} lang={lang} t={t} /></label>
          <label>{t("q_lang")}<LangSelect value={c.lang} onChange={(v) => setC({ ...c, lang: v })} t={t} /></label>
          <Days label={t("online_days")} lang={lang} value={c.upload_days} onChange={(upload_days) => { setSaved(false); setC({ ...c, upload_days }); }} />
          <Days label={t("offline_days")} lang={lang} value={c.offline_days} onChange={(offline_days) => { setSaved(false); setC({ ...c, offline_days }); }} />
          <label className="tickbox"><input type="checkbox" checked={c.open} onChange={(e) => setC({ ...c, open: e.target.checked })} />{t("open_class")}</label>
          <div className="row wrap"><Act t={t} disabled={!c.name.trim()} run={async () => { await api.editClass(cls.id, { ...c, name: c.name.trim() }); await reload(); setSaved(true); }}>{t("save")}</Act>{saved && <span className="muted" role="status">{t("saved")}</span>}</div>
        </form>
      </Box>
      <ClassSchoolBox ctx={ctx} cls={cls} reload={reload} />
      <p><Act t={t} kind="btn sm ghost danger" ask={t("delete_class_q")} run={async () => { await api.deleteClass(cls.id); go("/"); }}>{t("delete_class")}</Act></p>
     </div>
    </div>
  );
}

function ClassSchoolBox({ ctx, cls, reload }: { ctx: Ctx; cls: ClassData; reload: () => Promise<unknown> }) {
  const me = useMySchool(ctx.api.school);
  if (me === undefined) return null;
  return <ClassSchool api={ctx.api.school} t={ctx.t} cid={cls.id} school={cls.school ?? ""} me={me} changed={reload} />;
}
