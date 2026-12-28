import { useState } from "react";
import { day, type Key } from "../i18n";
import { ErrorBox, Loading } from "../ui";
import { Act, useLoad } from "../teacher/parts";
import type { Department, SchoolRole } from "./api";
import type { SCtx } from "./School";

/** Departments, codes to join, and who is who. Heads see it; administrators change it. */
export function People({ ctx }: { ctx: SCtx }) {
  const { api, t, lang, me } = ctx;
  const { value: s, error, reload } = useLoad(api.staff, [api]);
  const { value: catalog } = useLoad(api.catalog, [api]);
  const [role, setRole] = useState<SchoolRole>("teacher");
  const [dep, setDep] = useState("");
  const [refused, setRefused] = useState<string | null>(null); // the person whose change was refused
  const [copied, setCopied] = useState("");
  const [editing, setEditing] = useState<string | null>(null); // the id of a department, or "new"
  const admin = me.role === "admin";
  if (error) return <ErrorBox t={t} error={error} retry={reload} />;
  if (!s) return <Loading t={t} />;
  const subjectName = (slug: string) => { const x = catalog?.find((c) => c.subject_slug === slug); return x ? (lang === "ar" ? x.name_ar : x.name_en) : slug; };
  const depName = (id: string) => s.departments.find((d) => d.id === id)?.name ?? "";
  const change = async (uid: string, part: Parameters<typeof api.setPerson>[1]) => {
    setRefused(null);
    try { await api.setPerson(uid, part); } catch { setRefused(uid); }
    await reload();
  };
  const keep = async (list: Partial<Department>[]) => { await api.departments(list); await reload(); };
  return (
    <>
      <section>
        <h2>{t("sc_departments")}</h2>
        {s.departments.length === 0 && <p className="muted">{t("sc_dep_none")}</p>}
        <ul className="list">{s.departments.map((d) => editing === d.id ? (
          <li key={d.id}><DepartmentForm ctx={ctx} catalog={catalog ?? []} start={d} save={(x) => keep(s.departments.map((o) => (o.id === d.id ? { ...x, id: d.id } : o)))} close={() => setEditing(null)} /></li>
        ) : (
          <li key={d.id} className="row between wrap">
            <span><b><bdi>{d.name}</bdi></b><small>{d.subjects.map(subjectName).join(lang === "ar" ? "، " : ", ")}</small></span>
            {admin && <span className="row">
              <button type="button" className="link tight" onClick={() => setEditing(d.id)}>{t("sc_dep_edit")}</button>
              <Act t={t} kind="link tight danger" ask={t("sc_dep_remove_q", { n: d.name })} run={() => keep(s.departments.filter((o) => o.id !== d.id))}>{t("remove")}</Act>
            </span>}
          </li>
        ))}</ul>
        {admin && (editing === "new"
          ? <DepartmentForm ctx={ctx} catalog={catalog ?? []} save={(x) => keep([...s.departments, x])} close={() => setEditing(null)} />
          : <p><button type="button" className="btn ghost" onClick={() => setEditing("new")}>{t("sc_add_dep")}</button></p>)}
      </section>
      {admin && (
        <section>
          <h2>{t("sc_codes")}</h2>
          <p className="muted small">{t("sc_codes_note")}</p>
          <div className="row wrap">
            <label>{t("sc_role")}<select value={role} onChange={(e) => setRole(e.target.value as SchoolRole)}>{(["teacher", "head", "admin"] as const).map((r) => <option key={r} value={r}>{t(`sc_role_${r}`)}</option>)}</select></label>
            {role === "head" && <label>{t("sc_department")}<select value={dep} onChange={(e) => setDep(e.target.value)}><option value="">{t("sc_choose")}</option>{s.departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}</select></label>}
            <Act t={t} disabled={role === "head" && !dep} run={async () => { await api.newCode(role, role === "head" ? [dep] : []); await reload(); }}>{t("sc_new_code")}</Act>
          </div>
          <ul className="list">{s.codes.map((c) => (
            <li key={c.code} className="row between">
              <span><b className="code" dir="ltr">{c.code}</b> <small>{[t(`sc_role_${c.role}`), ...c.departments.map(depName), t("sc_expires", { d: day(c.expires_at, lang) })].filter(Boolean).join(" · ")}</small></span>
              <span className="row">
                <button type="button" className="link tight" onClick={() => navigator.clipboard.writeText(t("sc_code_message", { n: me.name, c: c.code, u: `${location.origin}/${c.role === "teacher" ? "teacher" : "school"}` })).then(() => setCopied(c.code), () => {})}>{t(copied === c.code ? "copied" : "sc_code_copy")}</button>
                <Act t={t} kind="link tight danger" run={async () => { await api.dropCode(c.code); await reload(); }}>{t("remove")}</Act>
              </span>
            </li>
          ))}</ul>
        </section>
      )}
      <section>
        <h2>{t("sc_people")}</h2>
        <ul className="list">{s.staff.map((p) => (
          <li key={p.uid}>
            <div className="row between wrap">
              <span><b><bdi>{p.name}</bdi></b><small>{[t(`sc_role_${p.role}` as Key), ...p.departments.map(depName), p.subjects.map(subjectName).join("، ")].filter(Boolean).join(" · ")}</small></span>
              {admin && (
                <span className="row wrap">
                  <select aria-label={t("sc_role")} value={p.role} onChange={(e) => change(p.uid, { role: e.target.value as SchoolRole, ...(e.target.value === "head" && !p.departments.length && s.departments[0] ? { departments: [s.departments[0].id] } : {}) })}>
                    {(["teacher", "head", "admin"] as const).map((r) => <option key={r} value={r}>{t(`sc_role_${r}`)}</option>)}
                  </select>
                  {p.role === "head" && <select aria-label={t("sc_department")} value={p.departments[0] ?? ""} onChange={(e) => change(p.uid, { departments: [e.target.value] })}>
                    {s.departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}</select>}
                  <Act t={t} kind="link tight danger" ask={t("sc_remove_q")} run={async () => { await api.removePerson(p.uid); await reload(); }}>{t("remove")}</Act>
                </span>
              )}
            </div>
            {refused === p.uid && <p role="alert" className="note bad">{t(s.departments.length ? "sc_role_no" : "sc_role_no_dep")}</p>}
            {p.classes.length > 0 && <small className="muted">{p.classes.map((c) => `${c.name} · ${subjectName(c.subject_slug)} · ${t("students_n", { n: c.students })}`).join(" | ")}</small>}
          </li>
        ))}</ul>
      </section>
    </>
  );
}

/** One department at a time, saved by itself. It says what is missing instead of leaving it out. */
function DepartmentForm({ ctx: { t, lang }, catalog, start, save, close }: { ctx: SCtx; catalog: { subject_slug: string; name_ar: string; name_en: string }[]; start?: Department; save: (d: Partial<Department>) => Promise<unknown>; close: () => void }) {
  const [name, setName] = useState(start?.name ?? "");
  const [subjects, setSubjects] = useState<string[]>(start?.subjects ?? []);
  const [missing, setMissing] = useState<Key | null>(null);
  return (
    <form className="panel" onSubmit={(e) => e.preventDefault()}>
      <h3>{t(start ? "sc_dep_edit" : "sc_dep_new")}</h3>
      <label>{t("sc_dep_name")}<input autoFocus maxLength={60} placeholder={t("sc_dep_ph")} value={name} onChange={(e) => { setName(e.target.value); setMissing(null); }} /></label>
      <fieldset><legend>{t("sc_dep_subjects")}</legend>
        <div className="chips">{catalog.map((c) => {
          const on = subjects.includes(c.subject_slug);
          return <button key={c.subject_slug} type="button" className="chip" aria-pressed={on} onClick={() => { setSubjects(on ? subjects.filter((y) => y !== c.subject_slug) : [...subjects, c.subject_slug]); setMissing(null); }}>{lang === "ar" ? c.name_ar : c.name_en}</button>;
        })}</div>
      </fieldset>
      {missing && <p role="alert" className="note bad">{t(missing)}</p>}
      <div className="row wrap">
        <Act t={t} run={async () => {
          if (!name.trim()) return setMissing("sc_dep_need");
          if (!subjects.length) return setMissing("sc_dep_subject_need");
          await save({ name: name.trim(), subjects });
          close();
        }}>{t("sc_dep_save")}</Act>
        <button type="button" className="link" onClick={close}>{t("cancel")}</button>
      </div>
    </form>
  );
}
