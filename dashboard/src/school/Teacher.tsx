import { useState } from "react";
import type { Key, Lang, T } from "../i18n";
import { Act, pct, useLoad, when } from "../teacher/parts";
import type { Me, SchoolApi } from "./api";

/** On a teacher's home page: their school and its trainings, or a box to join one. */
export function MySchool({ api, t, lang, me, changed }: { api: SchoolApi; t: T; lang: Lang; me: Me | null; changed: () => Promise<unknown> }) {
  const [code, setCode] = useState("");
  const { value: list } = useLoad(() => (me ? api.myTrainings() : Promise.resolve([])), [api, me]);
  if (!me)
    return (
      <details className="followed">
        <summary>{t("sc_join")}</summary>
        <p className="muted small">{t("sc_join_note")}</p>
        <form className="row wrap" onSubmit={(e) => e.preventDefault()}>
          <label>{t("sc_code")}<input dir="ltr" maxLength={20} autoComplete="off" value={code} onChange={(e) => setCode(e.target.value)} /></label>
          <Act t={t} disabled={code.trim().length < 6} run={async () => { await api.join(code.trim()); await changed(); }}>{t("sc_join_go")}</Act>
        </form>
      </details>
    );
  return (
    <section className="followed">
      <div className="row between wrap">
        <h2>{t("sc_your_school")}: <bdi>{me.name}</bdi></h2>
        {me.role !== "teacher" && !me.paused && <a className="btn ghost" href="/school">{t("sc_open_school")}</a>}
      </div>
      {me.paused && <p className="note">{t("sc_paused")}. {t("sc_paused_text")}</p>}
      {list && list.length > 0 && (
        <>
          <h3>{t("sc_my_trainings")}</h3>
          <ul className="people">{list.map((x) => (
            <li key={x.id}><a href={`#/training/${x.id}`}>
              <span className="grow"><b><bdi>{x.title || x.topic}</bdi></b>
                <small>{[x.subject_name, x.topic, x.status === "done" ? `${t("sc_status_done")} · ${pct(x.score)}` : t(`sc_state_${x.state}` as Key, { d: when(x.starts_at, lang) })].join(" · ")}</small></span>
              <span className="chev" aria-hidden /></a></li>
          ))}</ul>
        </>
      )}
      <p><Act t={t} kind="link tight danger" ask={t("sc_leave_q")} run={async () => { await api.leave(); await changed(); }}>{t("sc_leave")}</Act></p>
    </section>
  );
}

/** In a class's settings: does this class belong to the school? */
export function ClassSchool({ api, t, cid, school, me, changed }: { api: SchoolApi; t: T; cid: string; school: string; me: Me | null; changed: () => Promise<unknown> }) {
  if (!me && !school) return null;
  return (
    <section>
      <h2>{t("sc_your_school")}</h2>
      {school ? <p>{t("sc_class_in", { n: school })}</p> : null}
      <p className="muted small">{t("sc_class_in_note")}</p>
      {school ? <Act t={t} kind="btn ghost" run={async () => { await api.linkClass(cid, false); await changed(); }}>{t("sc_class_leave")}</Act>
        : me && <Act t={t} run={async () => { await api.linkClass(cid, true); await changed(); }}>{t("sc_class_join", { n: me.name })}</Act>}
    </section>
  );
}
