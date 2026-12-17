import { useState } from "react";
import { day, type Key } from "../i18n";
import type { ClassData, PartnerClass } from "./api";
import { Act, useLoad, type Ctx } from "./parts";

/** Sahahly for this class, only while the connection is switched on: a code, then who is who. Each student agrees in the app. */
export function Partner({ ctx, cls }: { ctx: Ctx; cls: ClassData }) {
  const { api, t, lang } = ctx;
  const { value: p, setValue, reload } = useLoad(() => api.partner(cls.id), [api, cls.id]);
  const [code, setCode] = useState<string | null>(null);
  const [chosen, setChosen] = useState<Record<string, string>>({});
  if (!p?.enabled) return null;
  const name = p.name[lang];
  const waiting = p.rows.filter((r) => r.state === "teacher");
  const pick = (r: PartnerClass["rows"][number]) => chosen[r.id] ?? r.suggested ?? "";
  const ready = waiting.filter((r) => pick(r));
  const nameOf = (uid: string | null) => p.members.find((m) => m.student === uid)?.name ?? "";
  return (
    <section>
      <div className="row between wrap">
        <h2>{t("pt_title", { n: name })}</h2>
        {p.connected && <Act t={t} kind="link danger" ask={t("pt_end_q", { n: name })} run={async () => { await api.partnerEnd(cls.id); setCode(null); await reload(); }}>{t("pt_end")}</Act>}
      </div>
      <p className="muted small">{t("pt_note", { n: name })}</p>
      {!p.connected && (code
        ? <div className="id-card"><div className="grow"><h2>{t("code")}</h2><p>{t("pt_code", { n: name })}</p></div><output dir="ltr">{code}</output>
            <button className="btn ghost" onClick={() => reload()}>{t("pt_check")}</button></div>
        : <Act t={t} run={async () => setCode((await api.partnerCode(cls.id)).code)}>{t("pt_connect", { n: name })}</Act>)}
      {p.connected && p.rows.length === 0 && <p className="note">{t("pt_waiting_list", { n: name, d: day(p.since!, lang) })}</p>}
      {waiting.length > 0 && (
        <>
          <h3>{t("pt_who")}</h3>
          <ul className="list">{waiting.map((r) => (
            <li key={r.id} className="row between wrap"><b><bdi>{r.name}</bdi></b>
              <select className="by-subject" aria-label={r.name} value={pick(r)} onChange={(e) => setChosen({ ...chosen, [r.id]: e.target.value })}>
                <option value="">{t("pt_nobody")}</option>
                {p.members.filter((m) => !m.taken).map((m) => <option key={m.student} value={m.student}>{m.name}</option>)}
              </select></li>
          ))}</ul>
          <Act t={t} disabled={ready.length === 0} run={async () => {
            let last = p;
            for (const r of ready) last = await api.partnerMatch(cls.id, r.id, pick(r));
            setValue(last);
            setChosen({});
          }}>{t("pt_ask", { c: ready.length })}</Act>
        </>
      )}
      {p.rows.some((r) => r.state !== "teacher") && (
        <ul className="list">{p.rows.filter((r) => r.state !== "teacher").map((r) => (
          <li key={r.id} className="row between"><span><bdi>{nameOf(r.student)}</bdi></span>
            <span className="row"><span className={`tag ${r.state === "active" ? "st-resolved" : r.state === "declined" ? "st-weak" : ""}`}>{t(`pt_${r.state}` as Key)}</span>
              {r.state === "student" && <Act t={t} kind="link tight" run={async () => setValue(await api.partnerMatch(cls.id, r.id, null))}>{t("pt_undo")}</Act>}</span></li>
        ))}</ul>
      )}
    </section>
  );
}
