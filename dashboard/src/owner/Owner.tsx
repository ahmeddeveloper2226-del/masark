import { useState } from "react";
import { day, type Lang, type T } from "../i18n";
import { Band, Box, ErrorBox, Loading, Meta } from "../ui";
import { Act, useLoad } from "../teacher/parts";
import type { OwnedSchool, OwnerApi, SchoolRequest } from "./api";

const home = () => `${location.origin}/school`; // the schools' own address

/** #/owner: the owner of Masark answers the schools. The server refuses everybody else. */
export function OwnerPage({ api, t, lang }: { api: OwnerApi; t: T; lang: Lang }) {
  const { value: desk, error, reload } = useLoad(api.desk, [api]);
  const [name, setName] = useState("");
  const [city, setCity] = useState("");
  if (error) return <ErrorBox t={t} error={error} retry={reload} />;
  if (!desk) return <Loading t={t} />;
  return (
    <>
      <Band title={t("ow_title")} sub={<p>{t("ow_only")}</p>} />
      <div className="stack">
      <Box icon="bell" title={<>{t("ow_waiting")}{desk.waiting.length > 0 && <span className="dot">{desk.waiting.length}</span>}</>}>
        {desk.waiting.length === 0 ? (
          <p className="muted">{t("ow_none")}</p>
        ) : (
          <>
            <p className="note">{t("ow_check")}</p>
            {desk.waiting.map((r) => (
              <RequestCard key={r.id} r={r} t={t} lang={lang}>
                <Act t={t} ask={t("ow_approve_q", { n: r.school })} run={async () => { await api.approve(r.id); await reload(); }}>{t("ow_approve")}</Act>
                <Act t={t} kind="btn ghost" ask={t("ow_refuse_q", { n: r.school })} run={async () => { await api.refuse(r.id); await reload(); }}>{t("ow_refuse")}</Act>
              </RequestCard>
            ))}
          </>
        )}
        <div className="note share"><p>{t("ow_share")}</p><Copy t={t} text={`${home()}#/register`} show /></div>
      </Box>
      <Box icon="school" title={t("ow_schools")}>
        {desk.schools.length === 0 && <p className="muted">{t("ow_no_schools")}</p>}
        {desk.schools.map((s) => <SchoolCard key={s.id} s={s} api={api} t={t} lang={lang} changed={reload} />)}
        <details>
          <summary>{t("ow_add")}</summary>
          <form className="panel" onSubmit={(e) => e.preventDefault()}>
            <div className="fields">
              <label>{t("rs_school")}<input maxLength={80} value={name} onChange={(e) => setName(e.target.value)} /></label>
              <label>{t("rs_city")}<input maxLength={60} value={city} onChange={(e) => setCity(e.target.value)} /></label>
            </div>
            <div><Act t={t} disabled={name.trim().length < 3} run={async () => { await api.add(name.trim(), city.trim()); setName(""); setCity(""); await reload(); }}>{t("ow_add_go")}</Act></div>
          </form>
        </details>
      </Box>
      {desk.refused.length > 0 && (
        <details className="box-body box">
          <summary>{t("ow_refused", { n: desk.refused.length })}</summary>
          {desk.refused.map((r) => (
            <RequestCard key={r.id} r={r} t={t} lang={lang}>
              <Act t={t} kind="btn ghost" ask={t("ow_approve_q", { n: r.school })} run={async () => { await api.approve(r.id); await reload(); }}>{t("ow_approve_after")}</Act>
            </RequestCard>
          ))}
        </details>
      )}
      </div>
    </>
  );
}

const Contact = ({ c }: { c: { person: string; job: string; phone: string } }) => (
  <p className="row wrap"><b><bdi>{c.person}</bdi></b><bdi>{c.job}</bdi><a className="btn sm ghost" dir="ltr" href={`tel:${c.phone}`}>{c.phone}</a></p>
);

function RequestCard({ r, t, lang, children }: { r: SchoolRequest; t: T; lang: Lang; children: React.ReactNode }) {
  return (
    <article className="panel school-card">
      <div><h3><bdi>{r.school}</bdi></h3><Meta items={[r.city, t("ow_asked", { d: day(r.created_at, lang) })]} /></div>
      <Contact c={r} />
      {r.note && <p className="pre muted"><bdi>{r.note}</bdi></p>}
      <div className="row wrap">{children}</div>
    </article>
  );
}

function SchoolCard({ s, api, t, lang, changed }: { s: OwnedSchool; api: OwnerApi; t: T; lang: Lang; changed: () => Promise<unknown> }) {
  const state = s.paused ? "ow_paused" : s.admins ? "ow_active" : "ow_wait_code";
  return (
    <article className="panel school-card">
      <div className="row between wrap top">
        <div><h3><bdi>{s.name}</bdi></h3><Meta items={[s.city, t("ow_facts", { s: s.students, c: s.classes, p: s.staff })]} /></div>
        <span className={`tag ${s.paused ? "st-weak" : s.admins ? "st-resolved" : ""}`}>{t(state)}</span>
      </div>
      {s.contact && <Contact c={s.contact} />}
      {s.code && !s.paused && (
        <div className="row wrap">
          <span>{t("ow_code")}: <b className="code" dir="ltr">{s.code.code}</b> <small>{t("ow_code_note", { d: day(s.code.expires_at, lang) })}</small></span>
          <Copy t={t} text={t("ow_message", { n: s.name, u: home(), c: s.code.code })} />
        </div>
      )}
      <div className="row wrap">
        {!s.paused && <Act t={t} kind="btn sm ghost" ask={s.code ? t("ow_new_code_q") : undefined} run={async () => { await api.newCode(s.id); await changed(); }}>{t("ow_new_code")}</Act>}
        {s.paused ? <Act t={t} kind="btn sm ghost" run={async () => { await api.pause(s.id, false); await changed(); }}>{t("ow_resume")}</Act>
          : <Act t={t} kind="btn sm ghost danger" ask={t("ow_pause_q", { n: s.name })} run={async () => { await api.pause(s.id, true); await changed(); }}>{t("ow_pause")}</Act>}
      </div>
    </article>
  );
}

function Copy({ t, text, show }: { t: T; text: string; show?: boolean }) {
  const [copied, setCopied] = useState(false);
  return (
    <div className="row wrap">
      {show && <bdi className="own-link" dir="ltr">{text}</bdi>}
      <button type="button" className="btn ghost" onClick={() => navigator.clipboard.writeText(text).then(() => setCopied(true), () => {})}>{t(copied ? "copied" : show ? "copy" : "ow_copy")}</button>
    </div>
  );
}
