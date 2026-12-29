import { useState } from "react";
import { Box, Meta } from "../ui";
import type { Key, Lang, T } from "../i18n";
import { Act, pct, useLoad, when } from "../teacher/parts";
import type { Me, SchoolApi } from "./api";

/** On a teacher's home page: their school and its trainings, or a box to join one. */
export function MySchool({ api, t, lang, me, changed }: { api: SchoolApi; t: T; lang: Lang; me: Me | null; changed: () => Promise<unknown> }) {
  const [code, setCode] = useState("");
  const { value: list } = useLoad(() => (me ? api.myTrainings() : Promise.resolve([])), [api, me]);
  if (!me)
    return (
      <Box title={t("sc_join")} note={t("sc_join_note")} icon="school">
        <form className="add" onSubmit={(e) => e.preventDefault()}>
          <label>{t("sc_code")}<input dir="ltr" maxLength={20} autoComplete="off" value={code} onChange={(e) => setCode(e.target.value)} /></label>
          <Act t={t} disabled={code.trim().length < 6} run={async () => { await api.join(code.trim()); await changed(); }}>{t("sc_join_go")}</Act>
        </form>
      </Box>
    );
  return (
    <Box title={<bdi>{me.name}</bdi>} note={t("sc_your_school")} icon="school" flush>
      {me.paused && <p className="note">{t("sc_paused")}. {t("sc_paused_text")}</p>}
      {list && list.length > 0 && (
        <>
          <p className="list-title"><b>{t("sc_my_trainings")}</b></p>
          <ul className="list">{list.map((x) => (
            <li key={x.id}>
              <div className="row between top"><b><bdi>{x.title || x.topic}</bdi></b><span className={x.status === "done" ? "tag st-resolved" : "tag"}>{x.status === "done" ? `${t("sc_status_done")} ${pct(x.score)}` : t(`sc_state_${x.state}` as Key, { d: when(x.starts_at, lang) })}</span></div>
              <Meta items={[x.subject_name, x.topic !== x.title && x.topic]} />
              <p><a className={x.status === "done" ? "btn sm ghost" : "btn sm"} href={`#/training/${x.id}`}>{t("open")}</a></p>
            </li>
          ))}</ul>
        </>
      )}
      <div className="box-pad last row wrap between">
        {me.role !== "teacher" && !me.paused && <a className="btn sm" href="/school">{t("sc_open_school")}</a>}
        <Act t={t} kind="btn sm ghost danger" ask={t("sc_leave_q")} run={async () => { await api.leave(); await changed(); }}>{t("sc_leave")}</Act>
      </div>
    </Box>
  );
}

/** In a class's settings: does this class belong to the school? */
export function ClassSchool({ api, t, cid, school, me, changed }: { api: SchoolApi; t: T; cid: string; school: string; me: Me | null; changed: () => Promise<unknown> }) {
  if (!me && !school) return null;
  return (
    <Box title={t("sc_your_school")} note={t("sc_class_in_note")} icon="school">
      {school ? <p>{t("sc_class_in", { n: school })}</p> : null}
      {school ? <Act t={t} kind="btn ghost" run={async () => { await api.linkClass(cid, false); await changed(); }}>{t("sc_class_leave")}</Act>
        : me && <Act t={t} run={async () => { await api.linkClass(cid, true); await changed(); }}>{t("sc_class_join", { n: me.name })}</Act>}
    </Box>
  );
}
