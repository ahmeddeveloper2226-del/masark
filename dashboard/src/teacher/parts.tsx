import { useEffect, useMemo, useRef, useState } from "react";
import { ApiError } from "../api";
import type { Key, Lang, T } from "../i18n";
import type { ClassData, Target, TeacherApi, TopicUnit } from "./api";

export interface Ctx { api: TeacherApi; t: T; lang: Lang }

export const pct = (v: number | null | undefined) => (v == null ? "—" : `${Math.round(v * 100)}%`);
export const num = (v: number | null | undefined) => (v == null ? "—" : Number.isInteger(v) ? String(v) : String(Math.round(v * 100) / 100));

export const when = (iso: string, lang: Lang) =>
  new Date(iso).toLocaleString(lang === "ar" ? "ar-EG-u-nu-latn" : "en-GB", { weekday: "short", day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });

/** "2026-12-20T18:00" (the teacher's own clock) <-> what the server wants. */
export const toIso = (local: string) => (local ? new Date(local).toISOString() : null);
export const toLocal = (iso: string | null) => {
  if (!iso) return "";
  const d = new Date(iso);
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
};

/** The server's reason, in the teacher's language. */
export function why(error: unknown, t: T): string {
  const x = error as ApiError;
  if (x?.status === 0) return t("err_net");
  if (x?.status === 429) return t("err_many");
  if (x?.status === 503 || x?.status === 502) return t("err_busy");
  const known: [string, Key][] = [["end date", "err_exam_end"], ["after the start", "err_ends"], ["already passed", "err_ends"], ["needs its answer", "err_unfinished"], ["question is empty", "err_unfinished"],
    ["two choices", "err_unfinished"], ["at least one question", "no_questions"], ["Choose a topic", "err_topic"], ["respectful", "bad_words"]];
  return t(known.find(([part]) => x?.message?.includes(part))?.[1] ?? "err_any");
}

/** Loads once, again with `reload`, and keeps the old value on screen while it does. */
export function useLoad<V>(get: () => Promise<V>, deps: unknown[]) {
  const [value, setValue] = useState<V | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const run = useRef(0);
  const reload = () => {
    const mine = ++run.current;
    setError(null);
    return get().then((v) => { if (mine === run.current) setValue(v); }, (e) => { if (mine === run.current) setError(e); });
  };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { reload(); }, deps);
  return { value, setValue, error, reload };
}

/** A button that shows it is working, and its error next to it. */
export function Act({ t, run, children, kind = "btn", disabled, ask }: { t: T; run: () => Promise<unknown>; children: React.ReactNode; kind?: string; disabled?: boolean; ask?: string }) {
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState<string | null>(null);
  const alive = useRef(true);
  useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);
  return (
    <>
      <button type="button" className={kind} disabled={busy || disabled} aria-busy={busy} onClick={async () => {
        if (ask && !confirm(ask)) return;
        setBusy(true);
        setNote(null);
        try { await run(); } catch (e) { if (alive.current) setNote(why(e, t)); } finally { if (alive.current) setBusy(false); }
      }}>{busy && <span className="spin" aria-hidden />}{children}</button>
      {note && <p role="status" className="note bad wide">{note}</p>}
    </>
  );
}

const WEEK = [5, 6, 0, 1, 2, 3, 4]; // Saturday first; 0 = Monday like the server
export function Days({ value, onChange, label, lang }: { value: number[]; onChange: (v: number[]) => void; label: string; lang: Lang }) {
  const name = (d: number) => new Date(2024, 0, 1 + d).toLocaleDateString(lang === "ar" ? "ar-EG" : "en-GB", { weekday: lang === "ar" ? "long" : "short" });
  return (
    <fieldset>
      <legend>{label}</legend>
      <div className="chips">
        {WEEK.map((d) => (
          <button key={d} type="button" className="chip" aria-pressed={value.includes(d)} onClick={() => onChange(value.includes(d) ? value.filter((x) => x !== d) : [...value, d])}>{name(d)}</button>
        ))}
      </div>
    </fieldset>
  );
}

/** Choose topics of the subject: search, units, chosen ones first. */
export function Topics({ ctx, subject, value, onChange, single }: { ctx: Ctx; subject: string; value: string[]; onChange: (v: string[]) => void; single?: boolean }) {
  const units = useTopics(ctx.api, subject);
  const [find, setFind] = useState("");
  const all = units.flatMap((u) => u.topics);
  const shown = units.map((u) => ({ ...u, topics: u.topics.filter((x) => !find.trim() || x.name.toLowerCase().includes(find.trim().toLowerCase())) })).filter((u) => u.topics.length);
  const toggle = (id: string) => onChange(value.includes(id) ? value.filter((x) => x !== id) : single ? [id] : [...value, id]);
  return (
    <fieldset className="topics">
      <legend>{ctx.t("topics")}</legend>
      {value.length > 0 && (
        <div className="chips">{value.map((id) => <button key={id} type="button" className="chip" aria-pressed onClick={() => toggle(id)}>{all.find((x) => x.id === id)?.name ?? id} ✕</button>)}</div>
      )}
      <input type="search" aria-label={ctx.t("search_topic")} placeholder={ctx.t("search_topic")} value={find} onChange={(e) => setFind(e.target.value)} />
      <div className="topic-list">
        {shown.map((u) => (
          <div key={u.id}>
            <h4>{u.name}</h4>
            {u.topics.filter((x) => !value.includes(x.id)).map((x) => <button key={x.id} type="button" onClick={() => toggle(x.id)}>{x.name}</button>)}
          </div>
        ))}
      </div>
    </fieldset>
  );
}

const cache = new Map<string, Promise<TopicUnit[]>>();
export function useTopics(api: TeacherApi, subject: string): TopicUnit[] {
  const [units, setUnits] = useState<TopicUnit[]>([]);
  useEffect(() => {
    const key = `${subject}:${document.documentElement.lang}`;
    if (!cache.has(key)) cache.set(key, api.topics(subject).catch(() => { cache.delete(key); return []; }));
    let on = true;
    cache.get(key)!.then((u) => { if (on) setUnits(u); });
    return () => { on = false; };
  }, [api, subject]);
  return units;
}

/** Whole class, a group, or chosen students. */
export function Who({ ctx, cls, value, onChange }: { ctx: Ctx; cls: ClassData; value: Target; onChange: (v: Target) => void }) {
  const { t } = ctx;
  const chosen = useMemo(() => new Set(value.students ?? []), [value]);
  return (
    <fieldset>
      <legend>{t("for_whom")}</legend>
      <div className="chips">
        <button type="button" className="chip" aria-pressed={value.type === "class"} onClick={() => onChange({ type: "class" })}>{t("whole_class")}</button>
        {cls.groups.map((g) => (
          <button key={g.id} type="button" className="chip" aria-pressed={value.type === "group" && value.group === g.id} onClick={() => onChange({ type: "group", group: g.id })}>{g.name}</button>
        ))}
        {cls.members.length > 0 && (
          <button type="button" className="chip" aria-pressed={value.type === "students"} onClick={() => onChange({ type: "students", students: value.students ?? [] })}>{t("some_students")}</button>
        )}
      </div>
      {value.type === "students" && (
        <div className="pick">
          {cls.members.map((m) => (
            <label key={m.student} className="tickbox">
              <input type="checkbox" checked={chosen.has(m.student)} onChange={() => {
                const next = new Set(chosen);
                if (!next.delete(m.student)) next.add(m.student);
                onChange({ type: "students", students: [...next] });
              }} /><bdi>{m.name}</bdi>
            </label>
          ))}
        </div>
      )}
    </fieldset>
  );
}

export const targetReady = (v: Target) => v.type !== "students" || (v.students?.length ?? 0) > 0;

export const Empty = ({ title, text, children }: { title: string; text: string; children?: React.ReactNode }) => (
  <section className="empty"><h2>{title}</h2><p className="muted">{text}</p>{children}</section>
);
