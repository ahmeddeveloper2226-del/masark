import { useEffect, useState } from "react";
import { day, gradeName, type Lang, type T } from "../i18n";
import { ErrorBox, Loading } from "../ui";
import { Act, Days, Empty, useLoad, type Ctx } from "./parts";

const GRADES = ["secondary:year_3", "secondary:year_2", "secondary:year_1", "prep:year_3", "prep:year_2", "prep:year_1"];
export const go = (path: string) => { location.hash = path; };

export function TeacherHome({ ctx, children }: { ctx: Ctx; children: React.ReactNode }) {
  const { api, t, lang } = ctx;
  const { value: home, error, reload } = useLoad(api.home, [api]);
  const [adding, setAdding] = useState(false);
  if (error) return <ErrorBox t={t} error={error} retry={reload} />;
  if (!home) return <Loading t={t} />;
  return (
    <>
      <TeacherId code={home.code} t={t} />
      <div className="head">
        <h1 className="grow">{t("classes")}</h1>
        {!adding && <button className="btn" onClick={() => setAdding(true)}>{t("new_class")}</button>}
      </div>
      {adding && <NewClass ctx={ctx} close={() => setAdding(false)} />}
      {home.classes.length === 0 && !adding && <Empty title={t("no_classes")} text={t("no_classes_text")} />}
      <ul className="people">
        {home.classes.map((c) => (
          <li key={c.id}>
            <a href={`#/c/${c.id}`}>
              <span className="avatar" style={{ background: "var(--soft)", color: "var(--brand-strong)" }} aria-hidden>{c.name.slice(0, 1)}</span>
              <span className="grow"><b><bdi>{c.name}</bdi></b><small>{c.subject_name} · {gradeName(c.grade, lang, t)} · {t("students_n", { n: c.students })}</small></span>
              {c.to_check > 0 && <span className="tag">{t("to_check_n", { n: c.to_check })}</span>}
              <span className="chev" aria-hidden />
            </a>
          </li>
        ))}
      </ul>
      <News ctx={ctx} />
      {children}
    </>
  );
}

/** What Masark told this teacher: a session finished, a student wrote. */
function News({ ctx: { api, t, lang } }: { ctx: Ctx }) {
  const { value: box } = useLoad(api.inbox, [api]);
  useEffect(() => { if (box?.unseen) api.inboxSeen().catch(() => {}); }, [api, box]);
  if (!box?.items.length) return null;
  const row = (i: (typeof box.items)[number]) => <li key={i.id}><b dir="auto">{i.title}</b>{!i.seen && <span className="tag"> {t("news_new")}</span>}<small dir="auto">{i.body} · {day(i.at, lang)}</small></li>;
  return (
    <section className="followed">
      <h2>{t("news")}</h2>
      <ul className="list">{box.items.slice(0, 4).map(row)}</ul>
      {box.items.length > 4 && <details><summary>{t("older")} ({box.items.length - 4})</summary><ul className="list">{box.items.slice(4, 30).map(row)}</ul></details>}
    </section>
  );
}

export function TeacherId({ code, t }: { code: string; t: T }) {
  const [copied, setCopied] = useState(false);
  return (
    <section className="id-card">
      <div className="grow">
        <h2>{t("my_id")}</h2>
        <p>{t("my_id_text")}</p>
      </div>
      <output dir="ltr">{code}</output>
      <button className="btn ghost" onClick={() => navigator.clipboard.writeText(code).then(() => setCopied(true), () => {})}>{t(copied ? "copied" : "copy")}</button>
    </section>
  );
}

function NewClass({ ctx, close }: { ctx: Ctx; close: () => void }) {
  const { api, t, lang } = ctx;
  const { value: subjects } = useLoad(api.catalog, [api]);
  const [f, set] = useState({ name: "", subject_slug: "math", grade: GRADES[0], lang: "en", upload_days: [] as number[], offline_days: [] as number[] });
  return (
    <form className="panel" onSubmit={(e) => e.preventDefault()}>
      <div className="fields">
        <label>{t("class_name")}<input maxLength={60} placeholder={t("class_name_ph")} value={f.name} onChange={(e) => set({ ...f, name: e.target.value })} /></label>
        <label>{t("subject")}<select value={f.subject_slug} onChange={(e) => set({ ...f, subject_slug: e.target.value })}>
          {(subjects ?? []).map((s) => <option key={s.subject_slug} value={s.subject_slug}>{lang === "ar" ? s.name_ar : s.name_en}</option>)}</select></label>
        <label>{t("grade")}<GradeSelect value={f.grade} onChange={(grade) => set({ ...f, grade })} lang={lang} t={t} /></label>
        <label>{t("q_lang")}<LangSelect value={f.lang} onChange={(v) => set({ ...f, lang: v })} t={t} /></label>
      </div>
      <Days label={t("online_days")} lang={lang} value={f.upload_days} onChange={(upload_days) => set({ ...f, upload_days })} />
      <Days label={t("offline_days")} lang={lang} value={f.offline_days} onChange={(offline_days) => set({ ...f, offline_days })} />
      <div className="row wrap">
        <Act t={t} disabled={!f.name.trim()} run={async () => { const c = await api.createClass({ ...f, name: f.name.trim() }); go(`/c/${c.id}/students`); }}>{t("create")}</Act>
        <button type="button" className="link" onClick={close}>{t("cancel")}</button>
      </div>
    </form>
  );
}

export const GradeSelect = ({ value, onChange, lang, t }: { value: string; onChange: (v: string) => void; lang: Lang; t: T }) => (
  <select value={value} onChange={(e) => onChange(e.target.value)}>{GRADES.map((g) => <option key={g} value={g}>{gradeName(g, lang, t)}</option>)}</select>
);
export const LangSelect = ({ value, onChange, t }: { value: string; onChange: (v: string) => void; t: T }) => (
  <select value={value} onChange={(e) => onChange(e.target.value)}><option value="en">{t("lang_en")}</option><option value="ar">{t("lang_ar")}</option></select>
);
