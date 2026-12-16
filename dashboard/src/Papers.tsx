import { useCallback, useEffect, useState } from "react";
import type { Api, Paper, PaperItem, PaperSummary, Student } from "./api";
import { day, type Key, type Lang, type T } from "./i18n";
import { Loading } from "./ui";
import MathText from "./MathText";

interface Props { api: Api; t: T; lang: Lang; student: Student; changed: () => void }

const n = (v: number | null) => (v == null ? "?" : Number.isInteger(v) ? String(v) : v.toFixed(1));
const statusKey = (p: PaperSummary): Key =>
  p.status === "confirmed" ? (p.verified === "teacher" ? "pap_teacher" : "pap_student") : p.status === "review" ? "pap_review" : p.status === "failed" ? "pap_failed" : "pap_reading";

/** Teacher only: the student's marked papers, each checked against its photo and confirmed. */
export function Papers({ api, t, lang, student, changed }: Props) {
  const [list, setList] = useState<PaperSummary[] | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const load = useCallback(() => { api.papers(student.uid).then(setList, () => setList([])); }, [api, student.uid]);
  useEffect(load, [load]);

  return (
    <section>
      <h2>{t("papers")}</h2>
      {!list ? <p className="muted">{t("loading")}…</p> : list.length === 0 ? <p className="muted">{t("no_papers")}</p> : (
        <ul className="list">
          {list.map((p) => (
            <li key={p.id}>
              <div className="row between top">
                <span><b>{p.subject_name}</b> · <bdi>{p.title || t(`kind_${p.kind}` as Key)}</bdi></span>
                {p.marks != null && <span className="num" dir="ltr">{n(p.marks)}/{n(p.max_marks)}</span>}
              </div>
              <small>{t(statusKey(p))} · {day(p.at, lang)}</small>
              {(p.status === "review" || p.status === "confirmed") && (
                <button className="link" aria-expanded={open === p.id} onClick={() => setOpen(open === p.id ? null : p.id)}>
                  {open === p.id ? t("close") : p.verified === "teacher" ? t("open") : t("pap_check")}
                </button>
              )}
              {open === p.id && <Check api={api} t={t} student={student} id={p.id} done={() => { load(); changed(); }} />}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

interface Row { item: PaperItem; marks: string; max: string }

function Check({ api, t, student, id, done }: { api: Api; t: T; student: Student; id: string; done: () => void }) {
  const [paper, setPaper] = useState<Paper | null>(null);
  const [rows, setRows] = useState<Row[]>([]);
  const [photos, setPhotos] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState<{ text: string; bad?: boolean } | null>(null);

  const show = (p: Paper) => {
    setPaper(p);
    setRows(p.items.map((item) => ({ item, marks: item.marks == null ? "" : String(item.marks), max: item.max_marks == null ? "" : String(item.max_marks) })));
  };
  useEffect(() => {
    let off = false;
    const urls: string[] = [];
    api.paper(student.uid, id).then(async (p) => {
      if (off) return;
      show(p);
      for (let i = 0; i < p.pages; i++) {
        const url = URL.createObjectURL(await api.photo(student.uid, id, i));
        if (off) { URL.revokeObjectURL(url); return; }
        urls.push(url);
        setPhotos([...urls]);
      }
    }).catch(() => { if (!off) setNote({ text: t("err_any"), bad: true }); });
    return () => { off = true; urls.forEach((u) => URL.revokeObjectURL(u)); };
  }, [api, id, student.uid, t]);

  if (!paper) return note ? <p className="note bad">{note.text}</p> : <Loading t={t} />;

  // marks are optional: a question without one counts nowhere
  const one = (r: Row) => (r.max.trim() === "" && r.marks.trim() !== "" && Number(r.marks) <= 1 ? { ...r, max: "1" } : r); // no maximum: out of 1
  const valid = rows.map(one).every((r) => r.marks.trim() === "" ? r.max.trim() === "" || Number(r.max) > 0 : Number(r.max) > 0 && Number(r.marks) >= 0 && Number(r.marks) <= Number(r.max));
  const edit = (i: number, change: Partial<Row>) => { setNote(null); setRows(rows.map((r, k) => (k === i ? { ...r, ...change } : r))); };

  const confirm = async () => {
    if (!valid) { setNote({ text: t("pap_bad"), bad: true }); return; }
    setBusy(true);
    try {
      show(await api.confirmPaper(student.uid, id, rows.map(one).map(({ item, marks, max }) => ({
        key: item.key, question: item.question || "—", answer: item.answer, marks: marks.trim() === "" ? null : Number(marks), max_marks: max.trim() === "" ? null : Number(max),
        topic_ids: item.topics.map((x) => x.id), mistake: item.mistake,
      }))));
      setNote({ text: t("pap_saved") });
      done();
    } catch { setNote({ text: t("err_any"), bad: true }); } finally { setBusy(false); }
  };

  return (
    <div className="check">
      <div className="photos">
        {photos.map((src, i) => <a key={src} href={src} target="_blank" rel="noreferrer"><img src={src} alt={`${t("photo")} ${i + 1}`} /></a>)}
      </div>
      <div>
        <ol className="questions">
          {rows.map((r, i) => {
            const changed = r.item.read_marks != null && r.item.marks !== r.item.read_marks;
            return (
              <li key={r.item.key}>
                <div className="row between top">
                  <p dir="auto" className="grow"><b>{r.item.number ?? i + 1}. <MathText text={r.item.question} /></b></p>
                  <span className="mark" dir="ltr">
                    <input inputMode="decimal" aria-label={`${t("mark")} ${i + 1}`} value={r.marks} onChange={(e) => edit(i, { marks: e.target.value })} />
                    /<input inputMode="decimal" aria-label={`${t("out_of")} ${i + 1}`} value={r.max} onChange={(e) => edit(i, { max: e.target.value })} />
                  </span>
                </div>
                <p dir="auto"><span className="muted">{t("his_answer")}: </span>{r.item.answer ? <MathText text={r.item.answer} /> : t("blank")}</p>
                {r.item.note && <p dir="auto"><span className="muted">{t("pap_note")}: </span><MathText text={r.item.note} /></p>}
                {r.marks.trim() === "" && (
                  <p className="row">
                    <button type="button" className="link" onClick={() => edit(i, { marks: r.max.trim() || "1", max: r.max.trim() || "1" })}>✓ {t("pap_right")}</button>
                    <button type="button" className="link" onClick={() => edit(i, { marks: "0", max: r.max.trim() || "1" })}>✗ {t("pap_wrong")}</button>
                  </p>
                )}
                <small>{[r.item.mistake && t(`mis_${r.item.mistake}` as Key), ...r.item.topics.map((x) => x.name)].filter(Boolean).join(" · ")}</small>
                {changed && <small className="warn">{t("pap_changed", { n: n(r.item.read_marks) })}</small>}
              </li>
            );
          })}
        </ol>
        {note && <p className={note.bad ? "note bad" : "note"} role="status">{note.text}</p>}
        <button className="btn" disabled={busy} onClick={confirm}>{t(paper.verified === "teacher" ? "pap_again" : "pap_confirm")}</button>
        <p className="small">{t("pap_confirm_note")}</p>
      </div>
    </div>
  );
}
