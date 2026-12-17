import { useState } from "react";
import { day, type Key } from "../i18n";
import { ErrorBox, Loading } from "../ui";
import type { ClassData, ClassPost } from "./api";
import { Act, Empty, useLoad, type Ctx } from "./parts";

/** What this class's students published in its subject: what was reported first. The teacher recommends, corrects, hides. */
export function Community({ ctx, cls }: { ctx: Ctx; cls: ClassData }) {
  const { api, t } = ctx;
  const { value: data, setValue, error, reload } = useLoad(() => api.community(cls.id), [api, cls.id]);
  const { value: best } = useLoad(() => api.ranking(cls.id, "progress"), [api, cls.id]);
  if (error) return <ErrorBox t={t} error={error} retry={reload} />;
  if (!data) return <Loading t={t} />;
  const act = (p: ClassPost, action: string, text = "", comment?: string) => async () => setValue(await api.moderate(cls.id, p.id, action, text, comment));
  return (
    <div className="cols">
      <div>
        <p className="muted small">{t("cm_note")}</p>
        {data.to_look > 0 && <p className="note bad">{t("cm_to_look", { n: data.to_look })}</p>}
        {data.posts.length === 0 ? <Empty title={t("cm_none")} text={t("cm_none_text")} />
          : <ul className="list">{data.posts.map((p) => <Post key={p.id} p={p} ctx={ctx} act={act} />)}</ul>}
      </div>
      <div>
        <section>
          <h2>{t("cm_improved")}</h2>
          <p className="muted small">{t("cm_improved_note")}</p>
          {best && best.length === 0 && <p className="muted">{t("cm_nobody")}</p>}
          <ol className="list plain-list">{best?.slice(0, 8).map((r) => (
            <li key={r.student} className="row between"><a className="plain" href={`#/c/${cls.id}/report/${encodeURIComponent(r.student)}`}><b>{r.rank}. <bdi>{r.name}</bdi></b></a><span className="num">{Math.round(r.score)}</span></li>
          ))}</ol>
        </section>
        <section>
          <h2>{t("cm_helpers")}</h2>
          {data.contributors.length === 0 && <p className="muted">{t("cm_nobody")}</p>}
          <ul className="list">{data.contributors.map((c) => (
            <li key={c.name}><b><bdi>{c.name}</bdi></b><small>{[t("cm_posts", { n: c.posts }), t("cm_helpful", { n: c.helpful }), c.picked > 0 && t("cm_picked", { n: c.picked })].filter(Boolean).join(" · ")}</small></li>
          ))}</ul>
        </section>
      </div>
    </div>
  );
}

const reasons = (r: Record<string, number>, t: Ctx["t"]) => Object.entries(r).map(([k, n]) => `${t(`why_${k}` as Key)} (${n})`).join(" · ");

function Post({ p, ctx: { t, lang }, act }: { p: ClassPost; ctx: Ctx; act: (p: ClassPost, action: string, text?: string, comment?: string) => () => Promise<void> }) {
  const [writing, setWriting] = useState<"correct" | "hide" | null>(null);
  const [text, setText] = useState("");
  const open = (what: "correct" | "hide") => { setWriting(what); setText(what === "correct" ? p.correction?.text ?? "" : ""); };
  const reported = Object.keys(p.reports).length > 0;
  return (
    <li className={reported || (p.hidden && !p.hidden_by_me) ? "q look" : "q"}>
      <div className="row between top">
        <span><b><bdi>{p.author.name}</bdi></b> · {t(`pk_${p.kind}` as Key)}<small>{[day(p.created_at, lang), p.topic_name, p.helpful_count > 0 && t("cm_helpful", { n: p.helpful_count })].filter(Boolean).join(" · ")}</small></span>
        <span className="row">{p.pick && <span className="tag st-resolved">✓ {t("cm_is_picked")}</span>}{p.hidden && <span className="tag st-weak">{t("cm_is_hidden")}</span>}</span>
      </div>
      {reported && <p className="warn small">{t("cm_reported")}: {reasons(p.reports, t)}</p>}
      <h3 dir="auto">{p.lesson}</h3>
      {p.text && (p.text.length > 280
        ? <details><summary>{t("cm_read")}</summary><p dir="auto" className="pre">{p.text}</p></details>
        : <p dir="auto" className="pre">{p.text}</p>)}
      {p.attachments.length > 0 && <p className="row wrap">{p.attachments.map((a) => <a key={a.id} className="link tight" href={a.url} target="_blank" rel="noreferrer">{a.type === "pdf" ? "PDF" : t("photo")}: <bdi>{a.name}</bdi></a>)}</p>}
      {p.correction && <p className="note" dir="auto">{t("cm_correction")}: {p.correction.text}</p>}
      {p.comments.length > 0 && (
        <details open={p.comments.some((c) => Object.keys(c.reports).length > 0)}>
          <summary>{t("cm_comments", { n: p.comments.length })}</summary>
          <ul>{p.comments.map((c) => (
            <li key={c.id}>
              <div className="row between top"><span dir="auto"><b><bdi>{c.author_name}</bdi></b>: {c.text}{c.is_answer && <small>{t("cm_best")}</small>}
                {Object.keys(c.reports).length > 0 && <small className="warn">{reasons(c.reports, t)}</small>}</span>
                <Act t={t} kind={c.hidden ? "link tight" : "link tight danger"} run={act(p, c.hidden ? "restore" : "hide", "", c.id)}>{t(c.hidden ? "cm_restore" : "cm_hide")}</Act></div>
            </li>
          ))}</ul>
        </details>
      )}
      {writing ? (
        <div className="panel">
          <label>{t(writing === "correct" ? "cm_correct_label" : "cm_why_label")}<textarea dir="auto" rows={3} maxLength={500} value={text} onChange={(e) => setText(e.target.value)} /></label>
          <div className="row wrap">
            <Act t={t} run={async () => { await act(p, writing, text)(); setWriting(null); }}>{t(writing === "correct" ? "save" : "cm_hide")}</Act>
            <button type="button" className="link" onClick={() => setWriting(null)}>{t("cancel")}</button>
          </div>
        </div>
      ) : (
        <div className="row wrap">
          {!p.hidden && <Act t={t} kind="link tight" run={act(p, p.pick ? "unpick" : "pick")}>{t(p.pick ? "cm_unpick" : "cm_pick")}</Act>}
          {!p.hidden && <button type="button" className="link tight" onClick={() => open("correct")}>{t("cm_correct")}</button>}
          {!p.hidden && <button type="button" className="link tight danger" onClick={() => open("hide")}>{t("cm_hide")}</button>}
          {(p.hidden || reported) && <Act t={t} kind="link tight" run={act(p, "restore")}>{t(p.hidden ? "cm_restore" : "cm_fine")}</Act>}
        </div>
      )}
    </li>
  );
}
