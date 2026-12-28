import { useState } from "react";
import type { ApiError } from "../api";
import type { Key, T } from "../i18n";
import { askToJoin, type Ask } from "./api";

/** #/register: a school asks to use Masark. Open to everybody, with or without an account. */
export function Register({ t, toggle }: { t: T; toggle: React.ReactNode }) {
  const [form, setForm] = useState<Ask>({ school: "", city: "", person: "", job: "", phone: "", note: "", website: "" });
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);
  const [error, setError] = useState<Key | null>(null);
  const field = (k: keyof Ask) => ({ value: form[k], onChange: (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => setForm({ ...form, [k]: e.target.value }) });
  return (
    <div className="door">
      <section className="door-brand">
        <img src={`${import.meta.env.BASE_URL}logo.png`} alt="" width="72" height="72" />
        <h1>{t("app")}</h1>
        <p className="lead">{t("rs_lead")}</p>
        <p>{t("rs_intro")}</p>
      </section>
      <main className="door-form">
        <div className="row between"><a className="link" href="#/">{t("rs_back")}</a>{toggle}</div>
        {done ? (
          <div className="empty done-box" role="status"><h2>{t("rs_done")}</h2><p>{t("rs_done_text")}</p></div>
        ) : (
          <form onSubmit={async (e) => {
            e.preventDefault();
            setBusy(true);
            setError(null);
            try { await askToJoin(form); setDone(true); } catch (x) {
              const s = (x as ApiError).status;
              setError(s === 0 ? "err_net" : s === 422 ? "rs_bad" : s === 429 ? "err_many" : "err_any");
            } finally { setBusy(false); }
          }}>
            <div><h2>{t("rs_title")}</h2><p className="muted">{t("rs_how")}</p></div>
            <label>{t("rs_school")}<input required minLength={3} maxLength={80} autoComplete="organization" {...field("school")} /></label>
            <label>{t("rs_city")}<input required minLength={2} maxLength={60} autoComplete="address-level2" {...field("city")} /></label>
            <label>{t("rs_person")}<input required minLength={2} maxLength={80} autoComplete="name" {...field("person")} /></label>
            <label>{t("rs_job")}<input required minLength={2} maxLength={60} placeholder={t("rs_job_ph")} autoComplete="organization-title" {...field("job")} /></label>
            <label>{t("rs_phone")}<input required type="tel" dir="ltr" minLength={7} maxLength={30} autoComplete="tel" {...field("phone")} /></label>
            <label>{t("rs_note")}<textarea rows={2} maxLength={500} placeholder={t("rs_note_ph")} {...field("note")} /></label>
            <input className="trap" tabIndex={-1} aria-hidden autoComplete="off" name="website" {...field("website")} />
            {error && <p role="alert" className="note bad">{t(error)}</p>}
            <button className="btn" disabled={busy}>{busy && <span className="spin" aria-hidden />}{t("rs_send")}</button>
            <p className="muted small">{t("rs_privacy")} <a className="link small" href="/privacy">{t("privacy")}</a></p>
          </form>
        )}
      </main>
    </div>
  );
}
