import { useState } from "react";
import { day, type Key } from "../i18n";
import type { ClassData, Order, OrderPage } from "./api";
import { Act, Topics, useLoad, type Ctx } from "./parts";

const OPEN = ["sent", "accepted", "working", "active"];
const TONE: Record<Order["state"], string> = { sent: "", accepted: "", working: "", delivered: "st-resolved", active: "st-resolved", ended: "", declined: "st-weak", cancelled: "" };

/** What can be ordered from Sahahly for this class. Nothing is shown until the service is switched on. */
export function useOrders(ctx: Ctx, cls: ClassData) {
  return useLoad(() => ctx.api.orders(cls.id), [ctx.api, cls.id]);
}

function Row({ o, ctx: { t, lang, api }, name, changed }: { o: Order; ctx: Ctx; name: string; changed: () => Promise<unknown> }) {
  return (
    <li>
      <div className="row between top">
        <span><b>{t(`ok_${o.kind}` as Key)}</b><small>{[day(o.created_at, lang), ...(o.spec.topic_names ?? []), ...(o.spec.tasks ?? []).map((x) => t(`ot_${x}` as Key))].join(" · ")}</small></span>
        <span className={`tag ${TONE[o.state]}`}>{t(`os_${o.state}` as Key)}</span>
      </div>
      {o.message && <p className="note" dir="auto">{name}: {o.message}</p>}
      {o.team && (
        <p>{o.team.assistants.map((a) => (a.role ? `${a.name} (${a.role})` : a.name)).join(lang === "ar" ? "، " : ", ")}
          <small>{o.team.office_hours.map((h) => `${new Date(2024, 0, 1 + h.day).toLocaleDateString(lang === "ar" ? "ar-EG" : "en-GB", { weekday: "long" })} ${h.from}–${h.to}`).join(" · ")}</small>
          {o.team.contact.startsWith("https://") ? <a className="link tight" href={o.team.contact} target="_blank" rel="noreferrer">{t("o_contact")}</a> : <bdi dir="ltr">{o.team.contact}</bdi>}</p>
      )}
      <div className="row wrap">
        {o.works.map((w, i) => <a key={w} className="link tight" href={`#/w/${w}`}>{t("o_open")}{o.works.length > 1 && ` ${i + 1}`}</a>)}
        {OPEN.includes(o.state) && <Act t={t} kind="link tight danger" ask={t(o.state === "active" ? "o_end_q" : "o_cancel_q")} run={async () => { await api.cancelOrder(o.id); await changed(); }}>{t(o.state === "active" ? "o_end" : "cancel")}</Act>}
      </div>
    </li>
  );
}

/** On the homework page: ask Sahahly to write it. It comes back as a draft. */
export function OrderMaterials({ ctx, cls, page, changed }: { ctx: Ctx; cls: ClassData; page: OrderPage; changed: () => Promise<unknown> }) {
  const { api, t, lang } = ctx;
  const [open, setOpen] = useState(false);
  const [f, set] = useState({ kind: "homework", topics: [] as string[], questions: 10, difficulty: "mixed", needed_by: "", notes: "" });
  const orders = page.orders.filter((o) => o.service === "materials");
  if (!page.materials && orders.length === 0) return null;
  const name = page.name[lang];
  return (
    <section className="panel">
      <div className="row between wrap"><h2>{t("o_title", { n: name })}</h2>{page.materials && !open && <button className="btn" onClick={() => setOpen(true)}>{t("o_new")}</button>}</div>
      <p className="muted small">{t("o_note", { n: name })}</p>
      {open && (
        <form onSubmit={(e) => e.preventDefault()}>
          <div className="chips">{(["homework", "exam", "classified"] as const).map((k) => <button key={k} type="button" className="chip" aria-pressed={f.kind === k} onClick={() => set({ ...f, kind: k })}>{t(`ok_${k}`)}</button>)}</div>
          <Topics ctx={ctx} cls={cls} value={f.topics} onChange={(topics) => set({ ...f, topics: topics.slice(0, 10) })} />
          <div className="fields">
            <label>{t("o_count")}<input type="number" min={1} max={60} value={f.questions} onChange={(e) => set({ ...f, questions: Math.max(1, Math.min(60, Number(e.target.value) || 1)) })} /></label>
            <label>{t("difficulty")}<select value={f.difficulty} onChange={(e) => set({ ...f, difficulty: e.target.value })}>{(["mixed", "easy", "medium", "hard"] as const).map((d) => <option key={d} value={d}>{t(`d_${d}`)}</option>)}</select></label>
            <label>{t("o_by")}<input type="date" value={f.needed_by} onChange={(e) => set({ ...f, needed_by: e.target.value })} /></label>
          </div>
          <label>{t("o_details")}<textarea dir="auto" rows={3} maxLength={1500} placeholder={t("o_details_ph")} value={f.notes} onChange={(e) => set({ ...f, notes: e.target.value })} /></label>
          <div className="row wrap">
            <Act t={t} disabled={!f.topics.length && !f.notes.trim()} run={async () => { await api.order(cls.id, { service: "materials", ...f, needed_by: f.needed_by || null }); setOpen(false); await changed(); }}>{t("o_send", { n: name })}</Act>
            <button type="button" className="link" onClick={() => setOpen(false)}>{t("cancel")}</button>
          </div>
        </form>
      )}
      {orders.length > 0 && <ul className="list">{orders.map((o) => <Row key={o.id} o={o} ctx={ctx} name={name} changed={changed} />)}</ul>}
    </section>
  );
}

const TASKS = ["follow_up", "questions", "marking", "parents", "operations"] as const;

/** In the class settings: a team that helps to run the class. */
export function Assistants({ ctx, cls }: { ctx: Ctx; cls: ClassData }) {
  const { api, t, lang } = ctx;
  const { value: page, reload } = useOrders(ctx, cls);
  const [open, setOpen] = useState(false);
  const [f, set] = useState({ tasks: ["follow_up", "questions"] as string[], hours: "", phone: "", start: "", notes: "" });
  const orders = page?.orders.filter((o) => o.service === "assistants") ?? [];
  if (!page || (!page.assistants && orders.length === 0)) return null;
  const name = page.name[lang], running = orders.some((o) => OPEN.includes(o.state));
  return (
    <section>
      <div className="row between wrap"><h2>{t("oa_title")}</h2>{page.assistants && !running && !open && <button className="btn" onClick={() => setOpen(true)}>{t("oa_new")}</button>}</div>
      <p className="muted small">{t("oa_note", { n: name })}</p>
      {open && (
        <form className="panel" onSubmit={(e) => e.preventDefault()}>
          <fieldset><legend>{t("oa_tasks")}</legend>
            {TASKS.map((x) => <label key={x} className="tickbox"><input type="checkbox" checked={f.tasks.includes(x)} onChange={() => set({ ...f, tasks: f.tasks.includes(x) ? f.tasks.filter((y) => y !== x) : [...f.tasks, x] })} />{t(`ot_${x}`)}</label>)}
          </fieldset>
          <div className="fields">
            <label>{t("oa_hours")}<input maxLength={300} placeholder={t("oa_hours_ph")} value={f.hours} onChange={(e) => set({ ...f, hours: e.target.value })} /></label>
            <label>{t("oa_start")}<input type="date" value={f.start} onChange={(e) => set({ ...f, start: e.target.value })} /></label>
            <label>{t("oa_phone")}<input dir="ltr" type="tel" maxLength={30} autoComplete="tel" value={f.phone} onChange={(e) => set({ ...f, phone: e.target.value })} /></label>
          </div>
          <label>{t("o_details")}<textarea dir="auto" rows={3} maxLength={1500} value={f.notes} onChange={(e) => set({ ...f, notes: e.target.value })} /></label>
          <p className="muted small">{t("oa_privacy", { n: name })}</p>
          <div className="row wrap">
            <Act t={t} disabled={!f.tasks.length || f.phone.replace(/\D/g, "").length < 8} run={async () => { await api.order(cls.id, { service: "assistants", ...f, start: f.start || null }); setOpen(false); await reload(); }}>{t("o_send", { n: name })}</Act>
            <button type="button" className="link" onClick={() => setOpen(false)}>{t("cancel")}</button>
          </div>
        </form>
      )}
      {orders.length > 0 && <ul className="list">{orders.map((o) => <Row key={o.id} o={o} ctx={ctx} name={name} changed={reload} />)}</ul>}
    </section>
  );
}
