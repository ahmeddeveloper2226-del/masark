import { useEffect, useRef, useState } from "react";
import { ErrorBox, Icon, Loading, Meta } from "../ui";
import type { ClassData, Message } from "./api";
import { Act, useLoad, when, type Ctx } from "./parts";

/** The class (and its groups) on one side, one student at a time on the other. */
export function Messages({ ctx, cls, with: uid, read }: { ctx: Ctx; cls: ClassData; with?: string; read: () => void }) {
  const { api, t, lang } = ctx;
  const student = cls.members.find((m) => m.student === uid);
  const { value: list, setValue, error, reload } = useLoad<Message[]>(() => (student ? api.thread(student.student) : api.classMessages(cls.id)), [api, cls.id, student?.student]);
  const [text, setText] = useState("");
  const [group, setGroup] = useState<string | null>(null);
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => { end.current?.scrollIntoView({ block: "nearest" }); }, [list]);
  const opened = student && list ? student.unread : 0;
  useEffect(() => { if (opened) read(); }, [opened]); // eslint-disable-line react-hooks/exhaustive-deps
  const base = `#/c/${cls.id}/messages`;
  return (
    <div className="talk">
      <nav className="who">
        <a href={base} aria-current={!student ? "page" : undefined}><b>{t("class_msgs")}</b></a>
        {[...cls.members].sort((a, b) => b.unread - a.unread).map((m) => (
          <a key={m.student} href={`${base}/${encodeURIComponent(m.student)}`} aria-current={student === m ? "page" : undefined}><bdi className="grow">{m.name}</bdi>{m.unread > 0 && <span className="dot">{m.unread}</span>}</a>
        ))}
      </nav>
      <section>
        <header className="box-head"><Icon name="messages" /><div className="grow"><h2><bdi>{student?.name ?? t("to_class")}</bdi></h2>{!student && <p>{t("one_way")}</p>}</div></header>
        <div className="talk-body">
        {error ? <ErrorBox t={t} error={error} retry={reload} /> : !list ? <Loading t={t} /> : (
          <div className="bubbles">
            {list.length === 0 && <p className="muted">{t("no_msgs")}</p>}
            {list.map((m) => (
              <div key={m.id} className={m.from === "student" ? "bubble" : "bubble mine"}>
                <p dir="auto">{m.text}</p>
                <Meta items={[m.group && t("to_group", { g: cls.groups.find((g) => g.id === m.group)?.name ?? "—" }), when(m.at, lang)]} />
              </div>
            ))}
            <div ref={end} />
          </div>
        )}
        <form onSubmit={(e) => e.preventDefault()}>
          {!student && cls.groups.length > 0 && (
            <div className="chips"><button type="button" className="chip" aria-pressed={!group} onClick={() => setGroup(null)}>{t("whole_class")}</button>
              {cls.groups.map((g) => <button key={g.id} type="button" className="chip" aria-pressed={group === g.id} onClick={() => setGroup(g.id)}>{g.name}</button>)}</div>
          )}
          <textarea dir="auto" rows={3} maxLength={1500} aria-label={t("write_ph")} placeholder={t("write_ph")} value={text} onChange={(e) => setText(e.target.value)} />
          <div className="row wrap"><Act t={t} disabled={!text.trim()} run={async () => {
            const m = student ? await api.tellStudent(student.student, text) : await api.tellClass(cls.id, text, group);
            setValue([...(list ?? []), m]);
            setText("");
          }}>{t("send_msg")}</Act></div>
        </form>
        </div>
      </section>
    </div>
  );
}
