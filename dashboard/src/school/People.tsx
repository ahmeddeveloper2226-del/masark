import { useEffect, useState } from "react";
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
  const [deps, setDeps] = useState<Partial<Department>[]>([]);
  const [role, setRole] = useState<SchoolRole>("teacher");
  const [dep, setDep] = useState("");
  const admin = me.role === "admin";
  useEffect(() => { if (s) setDeps(s.departments); }, [s]);
  if (error) return <ErrorBox t={t} error={error} retry={reload} />;
  if (!s) return <Loading t={t} />;
  const subjectName = (slug: string) => { const x = catalog?.find((c) => c.subject_slug === slug); return x ? (lang === "ar" ? x.name_ar : x.name_en) : slug; };
  const depName = (id: string) => s.departments.find((d) => d.id === id)?.name ?? "";
  return (
    <>
      <section>
        <h2>{t("sc_departments")}</h2>
        {admin ? (
          <form className="panel" onSubmit={(e) => e.preventDefault()}>
            {deps.map((d, i) => (
              <fieldset key={d.id ?? i}>
                <legend className="sr">{t("sc_dep_name")}</legend>
                <label>{t("sc_dep_name")}<input maxLength={60} value={d.name ?? ""} onChange={(e) => setDeps(deps.map((x, j) => (j === i ? { ...x, name: e.target.value } : x)))} /></label>
                <div className="chips" role="group" aria-label={t("sc_dep_subjects")}>{(catalog ?? []).map((c) => {
                  const on = d.subjects?.includes(c.subject_slug) ?? false;
                  return <button key={c.subject_slug} type="button" className="chip" aria-pressed={on} onClick={() => setDeps(deps.map((x, j) => (j === i ? { ...x, subjects: on ? x.subjects!.filter((y) => y !== c.subject_slug) : [...(x.subjects ?? []), c.subject_slug] } : x)))}>{lang === "ar" ? c.name_ar : c.name_en}</button>;
                })}</div>
                <button type="button" className="link tight danger" onClick={() => setDeps(deps.filter((_, j) => j !== i))}>{t("remove")}</button>
              </fieldset>
            ))}
            <div className="row wrap">
              <button type="button" className="btn ghost" onClick={() => setDeps([...deps, { name: "", subjects: [] }])}>{t("sc_add_dep")}</button>
              <Act t={t} run={async () => { await api.departments(deps.filter((d) => d.name?.trim())); await reload(); }}>{t("save")}</Act>
            </div>
          </form>
        ) : (
          <ul className="list">{s.departments.map((d) => <li key={d.id}><b>{d.name}</b><small>{d.subjects.map(subjectName).join("، ")}</small></li>)}</ul>
        )}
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
              <Act t={t} kind="link tight danger" run={async () => { await api.dropCode(c.code); await reload(); }}>{t("remove")}</Act>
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
                  <select aria-label={t("sc_role")} value={p.role} onChange={async (e) => { try { await api.setPerson(p.uid, { role: e.target.value as SchoolRole, ...(e.target.value === "head" && !p.departments.length && s.departments[0] ? { departments: [s.departments[0].id] } : {}) }); } finally { await reload(); } }}>
                    {(["teacher", "head", "admin"] as const).map((r) => <option key={r} value={r}>{t(`sc_role_${r}`)}</option>)}
                  </select>
                  {p.role === "head" && <select aria-label={t("sc_department")} value={p.departments[0] ?? ""} onChange={async (e) => { await api.setPerson(p.uid, { departments: [e.target.value] }); await reload(); }}>
                    {s.departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}</select>}
                  <Act t={t} kind="link tight danger" ask={t("sc_remove_q")} run={async () => { await api.removePerson(p.uid); await reload(); }}>{t("remove")}</Act>
                </span>
              )}
            </div>
            {p.classes.length > 0 && <small className="muted">{p.classes.map((c) => `${c.name} · ${subjectName(c.subject_slug)} · ${t("students_n", { n: c.students })}`).join(" | ")}</small>}
          </li>
        ))}</ul>
      </section>
    </>
  );
}
