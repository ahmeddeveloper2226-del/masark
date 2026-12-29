import { useState } from "react";
import { day, type Key } from "../i18n";
import { Box, ErrorBox, Loading, Meta } from "../ui";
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
        <Box title={t("tab_community")} note={t("cm_note")} icon="community">{data.to_look > 0 && <p className="note bad">{t("cm_to_look", { n: data.to_look })}</p>}</Box>
        {data.posts.length === 0 ? <Empty title={t("cm_none")} text={t("cm_none_text")} />
          : <ul className="q-list">{data.posts.map((p) => <Post key={p.id} p={p} ctx={ctx} act={act} />)}</ul>}
      </div>
      <div>
        <Box title={t("cm_improved")} note={t("cm_improved_note")} icon="overview" flush>
          {best && best.length === 0 && <p className="muted">{t("cm_nobody")}</p>}
          <ol className="list plain-list">{best?.slice(0, 8).map((r) => (
            <li key={r.student} className="row between"><a className="plain" href={`#/c/${cls.id}/report/${encodeURIComponent(r.student)}`}><b>{r.rank}. <bdi>{r.name}</bdi></b></a><span className="num">{Math.round(r.score)}</span></li>
          ))}</ol>
        </Box>
        <Box title={t("cm_helpers")} icon="students" flush>
          {data.contributors.length === 0 && <p className="muted">{t("cm_nobody")}</p>}
          <ul className="list">{data.contributors.map((c) => (
            <li key={c.name}><b><bdi>{c.name}</bdi></b><Meta items={[t("cm_posts", { n: c.posts }), t("cm_helpful", { n: c.helpful }), c.picked > 0 && t("cm_picked", { n: c.picked })]} /></li>
          ))}</ul>
        </Box>
      </div>
    </div>
  );
}

const reasons = (r: Record<string, number>, t: Ctx["t"]) => Object.entries(r).map(([k, n]) => `${t(`why_${k}` as Key)} (${n})`).join(" / ");

function Post({ p, ctx: { t, lang }, act }: { p: ClassPost; ctx: Ctx; act: (p: ClassPost, action: string, text?: string, comment?: string) => () => Promise<void> }) {
  const [writing, setWriting] = useState<"correct" | "hide" | null>(null);
  const [text, setText] = useState("");
  const open = (what: "correct" | "hide") => { setWriting(what); setText(what === "correct" ? p.correction?.text ?? "" : ""); };
  const reported = Object.keys(p.reports).length > 0;
  return (
    <li className={reported || (p.hidden && !p.hidden_by_me) ? "q look" : "q"}>
      <div className="row between top">
        <span><b><bdi>{p.author.name}</bdi></b><Meta items={[t(`pk_${p.kind}` as Key), day(p.created_at, lang), p.topic_name, p.helpful_count > 0 && t("cm_helpful", { n: p.helpful_count })]} /></span>
        <span className="row">{p.pick && <span className="tag st-resolved">✓ {t("cm_is_picked")}</span>}{p.hidden && <span className="tag st-weak">{t("cm_is_hidden")}</span>}</span>
      </div>
      {reported && <p className="warn small">{t("cm_reported")}: {reasons(p.reports, t)}</p>}
      <h3 dir="auto">{p.lesson}</h3>
      {p.text && (p.text.length > 280
        ? <details><summary>{t("cm_read")}</summary><p dir="auto" className="pre">{p.text}</p></details>
        : <p dir="auto" className="pre">{p.text}</p>)}
      {p.attachments.length > 0 && <p className="row wrap">{p.attachments.map((a) => <a key={a.id} className="btn sm ghost" href={a.url} target="_blank" rel="noreferrer">{a.type === "pdf" ? "PDF" : t("photo")}: <bdi>{a.name}</bdi></a>)}</p>}
      {p.correction && <p className="note" dir="auto">{t("cm_correction")}: {p.correction.text}</p>}
      {p.comments.length > 0 && (
        <details open={p.comments.some((c) => Object.keys(c.reports).length > 0)}>
          <summary>{t("cm_comments", { n: p.comments.length })}</summary>
          <ul>{p.comments.map((c) => (
            <li key={c.id}>
              <div className="row between top"><span dir="auto"><b><bdi>{c.author_name}</bdi></b>: {c.text}{c.is_answer && <small>{t("cm_best")}</small>}
                {Object.keys(c.reports).length > 0 && <small className="warn">{reasons(c.reports, t)}</small>}</span>
                <Act t={t} kind={c.hidden ? "btn sm ghost" : "btn sm ghost danger"} run={act(p, c.hidden ? "restore" : "hide", "", c.id)}>{t(c.hidden ? "cm_restore" : "cm_hide")}</Act></div>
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
        <div className="row wrap q-foot">
          {!p.hidden && <Act t={t} kind="btn sm ghost" run={act(p, p.pick ? "unpick" : "pick")}>{t(p.pick ? "cm_unpick" : "cm_pick")}</Act>}
          {!p.hidden && <button type="button" className="btn sm ghost" onClick={() => open("correct")}>{t("cm_correct")}</button>}
          {!p.hidden && <button type="button" className="btn sm ghost danger" onClick={() => open("hide")}>{t("cm_hide")}</button>}
          {(p.hidden || reported) && <Act t={t} kind="btn sm ghost" run={act(p, "restore")}>{t(p.hidden ? "cm_restore" : "cm_fine")}</Act>}
        </div>
      )}
    </li>
  );
}
