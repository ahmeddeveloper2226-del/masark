import { useCallback, useEffect, useMemo, useState } from "react";
import { ApiError, client, type Api, type Session, type Student } from "./api";
import { auth, type Account } from "./auth";
import { gradeName, translator, type Key, type Lang, type T } from "./i18n";
import { OwnerPage } from "./owner/Owner";
import { Register } from "./owner/Register";
import { StudentPage } from "./StudentPage";
import { SchoolPage } from "./school/School";
import { MySchool } from "./school/Teacher";
import { TrainingRun } from "./school/Training";
import { useMySchool } from "./school/useMySchool";
import { ClassPage } from "./teacher/ClassPage";
import { TeacherHome } from "./teacher/Home";
import { ReportPage } from "./teacher/Report";
import { WorkPage } from "./teacher/Work";
import { ErrorBox, Loading } from "./ui";

const savedLang = (): Lang => (localStorage.getItem("lang") === "en" ? "en" : "ar");

/** The open page lives in the address (#/s/<student>, #/c/<class>/<tab>, #/w/<work>), so refresh and the back button work. */
function useRoute(): string[] {
  const read = () => location.hash.replace(/^#\/?/, "").split("/").filter(Boolean).map(decodeURIComponent);
  const [parts, setParts] = useState(read);
  useEffect(() => {
    const on = () => setParts((old) => { const now = read(); if (old[1] !== now[1] || old[0] !== now[0]) window.scrollTo(0, 0); return now; });
    addEventListener("hashchange", on);
    return () => removeEventListener("hashchange", on);
  }, []);
  return parts;
}

/** Three separate addresses, one for each kind of person: /teacher, /school, /owner. */
type Door = "teacher" | "school" | "owner";
const DOOR: Door = (["school", "owner"] as const).find((d) => location.pathname.split("/")[1] === d) ?? "teacher";
const TITLE: Record<Door, Key> = { teacher: "dr_teacher", school: "dr_school", owner: "dr_owner" };

/** Links from before the pages had their own addresses. */
const old = location.hash.replace(/^#\/?/, "");
if (DOOR === "teacher" && old === "register") location.replace("/school#/register");
if (DOOR === "teacher" && old === "owner") location.replace("/owner");
if (DOOR === "teacher" && old.startsWith("school")) location.replace(`/school#/${old}`);

export function App() {
  const [lang, setLang] = useState<Lang>(savedLang);
  const [account, setAccount] = useState<Account | null | undefined>(undefined);
  const t = useMemo(() => translator(lang), [lang]);
  const [page] = useRoute();
  useEffect(() => auth.watch(setAccount), []);
  useEffect(() => {
    localStorage.setItem("lang", lang);
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === "ar" ? "rtl" : "ltr";
    document.title = `${t("app")} | ${t(TITLE[DOOR])}`;
  }, [lang, t]);

  const toggle = <button className="link" onClick={() => setLang(lang === "ar" ? "en" : "ar")}>{lang === "ar" ? "English" : "العربية"}</button>;
  if (DOOR === "school" && page === "register") return <Register t={t} toggle={toggle} />;
  if (account === undefined) return <Loading t={t} />;
  if (!account) return <SignIn t={t} toggle={toggle} />;
  return <SignedIn key={account.uid} account={account} t={t} lang={lang} toggle={toggle} />;
}

// ---------------------------------------------------------------- sign in
const AUTH_ERRORS: Record<string, Key> = {
  "auth/invalid-credential": "err_login", "auth/wrong-password": "err_login", "auth/user-not-found": "err_login",
  "auth/email-already-in-use": "err_exists", "auth/weak-password": "err_weak", "auth/invalid-email": "err_email",
  "auth/unauthorized-domain": "err_google", "auth/operation-not-allowed": "err_google", "auth/popup-blocked": "err_popup",
  "auth/too-many-requests": "err_many", "auth/network-request-failed": "err_net",
};

function SignIn({ t, toggle }: { t: T; toggle: React.ReactNode }) {
  const [creating, setCreating] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [note, setNote] = useState<{ text: string; bad: boolean } | null>(null);
  const [busy, setBusy] = useState(false);

  const run = async (fn: () => Promise<unknown>, done?: string) => {
    setBusy(true);
    setNote(null);
    try {
      await fn();
      if (done) setNote({ text: done, bad: false });
    } catch (e) {
      const code = (e as { code?: string }).code ?? "";
      if (code !== "auth/popup-closed-by-user" && code !== "auth/cancelled-popup-request")
        setNote({ text: t(AUTH_ERRORS[code] ?? "err_any"), bad: true });
    } finally {
      setBusy(false);
    }
  };
  const forgot = () => email.trim()
    ? run(() => auth.reset(email.trim()).catch((e) => { if (e?.code !== "auth/user-not-found") throw e; }), t("reset_sent"))
    : setNote({ text: t("need_email"), bad: true });

  return (
    <div className="door">
      <section className="door-brand">
        <img src={`${import.meta.env.BASE_URL}logo.png`} alt="" width="72" height="72" />
        <h1>{t("app")}</h1>
        <p className="lead">{t(TITLE[DOOR])}</p>
        <p>{t(DOOR === "school" ? "rs_intro" : DOOR === "owner" ? "ow_only" : "intro")}</p>
      </section>
      <main className="door-form">
        <div className="end">{toggle}</div>
        <form onSubmit={(e) => {
          e.preventDefault();
          run(() => (creating ? auth.signUp : auth.signIn)(email.trim(), password));
        }}>
          <h2>{t(creating ? "sign_up" : "sign_in")}</h2>
          <label>{t("email")}<input dir="ltr" type="email" required autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} /></label>
          <label>{t("password")}<input dir="ltr" type="password" required minLength={6} autoComplete={creating ? "new-password" : "current-password"} value={password} onChange={(e) => setPassword(e.target.value)} /></label>
          {note && <p role="status" className={note.bad ? "note bad" : "note"}>{note.text}</p>}
          <button className="btn" disabled={busy}>{t(creating ? "sign_up" : "sign_in")}</button>
          <button type="button" className="btn ghost" disabled={busy} onClick={() => run(auth.google)}>{t("google")}</button>
          <div className="row between">
            {DOOR !== "owner" && <button type="button" className="link" onClick={() => { setCreating(!creating); setNote(null); }}>{t(creating ? "to_sign_in" : "to_sign_up")}</button>}
            <button type="button" className="link" onClick={forgot}>{t("forgot")}</button>
          </div>
        </form>
        <div className="door-foot">
          {DOOR === "school" && <p>{t("rs_ask")} <a className="link" href="#/register">{t("rs_title")}</a></p>}
          {DOOR === "teacher" && <p className="small">{t("dr_parent_ask")} <a className="link small" href="/get">{t("dr_get_app")}</a></p>}
          <a className="link small" href="/privacy">{t("privacy")}</a>
        </div>
      </main>
    </div>
  );
}

// ---------------------------------------------------------------- signed in
function SignedIn({ account, t, lang, toggle }: { account: Account; t: T; lang: Lang; toggle: React.ReactNode }) {
  const api = useMemo(() => client(account), [account]);
  const [session, setSession] = useState<Session | null>(null);
  const [synced, setSynced] = useState<Lang | null>(null); // the language the server answers in
  const [error, setError] = useState<ApiError | null>(null);

  const load = useCallback(() => {
    setError(null);
    api.session().then((s) => { setSession(s); setSynced(s.language); }, setError);
  }, [api]);
  useEffect(load, [load]);

  const known = session?.role === "teacher" || session?.role === "school_admin";
  useEffect(() => { // topic and subject names come from the server in this language
    if (known && synced !== lang) api.setLanguage(lang).then(() => setSynced(lang), () => setSynced(lang));
  }, [api, lang, synced, known]);

  const bar = (
    <header className="bar">
      <a className="brand" href="#/"><img src={`${import.meta.env.BASE_URL}logo.png`} alt="" width="32" height="32" /><span>{t("app")} <small>{t(TITLE[DOOR])}</small></span></a>
      <span className="grow" />
      {toggle}
      <button className="link" onClick={() => { location.hash = "/"; auth.signOut(); }}>{t("sign_out")}</button>
    </header>
  );
  if (error) return <>{bar}<main className="page"><ErrorBox t={t} error={error} retry={load} /></main></>;
  if (!session) return <Loading t={t} />;
  const page = (children: React.ReactNode, narrow = false) => <>{bar}<main className={narrow ? "page narrow" : "page"}>{children}</main></>;
  if (DOOR === "owner") return page(session.owner ? <OwnerPage api={api.owner} t={t} lang={lang} /> : <Elsewhere title={t("dr_not_owner")} text={t("dr_not_owner_text", { e: account.email ?? "" })} />, !session.owner);
  if (session.role === "parent") return page(<Elsewhere title={t("dr_parent")} text={t("dr_parent_text")} href="/get" label={t("dr_get_app")} />, true);
  if (known && synced !== lang) return <>{bar}<Loading t={t} /></>;
  if (DOOR === "school") return page(<><SchoolDoor key={lang} api={api} t={t} lang={lang} session={session} joined={load} />{known && <Foot api={api} t={t} />}</>);
  if (session.role === "school_admin") return page(<Elsewhere title={t("dr_admin")} text={t("dr_admin_text")} href="/school" label={t("sc_open_school")} />, true);
  if (session.role !== "teacher") return page(<NewTeacher api={api} t={t} name={session.name ?? account.name ?? ""} done={load} />, true);
  return <>{bar}<Home key={lang} api={api} t={t} lang={lang} /></>;
}

/** Signed in, but this is not their page: say where theirs is. */
const Elsewhere = ({ title, text, href, label }: { title: string; text: string; href?: string; label?: string }) => (
  <div className="empty"><h1>{title}</h1><p>{text}</p>{href && <a className="btn as-link" href={href}>{label}</a>}</div>
);

function Foot({ api, t }: { api: Api; t: T }) {
  return (
    <p className="foot no-print">
      <a className="link small" href="/privacy">{t("privacy")}</a>
      <button className="link small danger" onClick={async () => {
        if (!confirm(t("delete_q"))) return;
        try { await api.deleteAccount(); await auth.signOut(); } catch { alert(t("err_any")); }
      }}>{t("delete")}</button>
    </p>
  );
}

function NewTeacher({ api, t, name, done }: { api: Api; t: T; name: string; done: () => void }) {
  const [fullName, setFullName] = useState(name);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  return (
    <form onSubmit={async (e) => {
      e.preventDefault();
      setBusy(true);
      setError(null);
      try { await api.setRole("teacher", fullName.trim()); done(); } catch (x) { setError(x as ApiError); } finally { setBusy(false); }
    }}>
      <div><h1>{t("dr_welcome")}</h1><p className="muted">{t("dr_welcome_text")}</p></div>
      <label>{t("your_name")}<input required minLength={2} maxLength={80} autoComplete="name" value={fullName} onChange={(e) => setFullName(e.target.value)} /></label>
      {error && <p role="alert" className="note bad">{t(error.status === 0 ? "err_net" : "err_any")}</p>}
      <button className="btn" disabled={busy}>{t("continue")}</button>
    </form>
  );
}

// ---------------------------------------------------------------- students
function Home({ api, t, lang }: { api: Api; t: T; lang: Lang }) {
  const [page, id, tab, extra] = useRoute();
  const ctx = useMemo(() => ({ api: api.teacher, t, lang }), [api, t, lang]);
  const setOpen = (uid: string | null) => { location.hash = uid ? `/s/${encodeURIComponent(uid)}` : "/"; };
  const [students, setStudents] = useState<Student[] | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const load = useCallback(() => {
    setError(null);
    return api.students().then(setStudents, setError);
  }, [api]);
  useEffect(() => { load(); }, [load, page]); // a student may have joined a class meanwhile

  if (page === "training" && id) return <main className="page narrow"><TrainingRun api={api.teacher.school} t={t} id={id} /></main>;
  if (page === "c" && id) return tab === "report" && extra ? <ReportPage ctx={ctx} cid={id} uid={extra} /> : <ClassPage key={id} ctx={ctx} id={id} tab={tab} extra={extra} />;
  if (page === "w" && id) return <WorkPage key={id} ctx={ctx} id={id} student={tab} />;
  if (error) return <main className="page"><ErrorBox t={t} error={error} retry={load} /></main>;
  if (!students) return <Loading t={t} />;
  const student = page === "s" && students.find((s) => s.uid === id);
  if (student)
    return <StudentPage key={id} api={api} t={t} lang={lang} student={student} back={() => history.back()} left={() => { setOpen(null); load(); }} />;

  const followed = students.filter((s) => !s.subjects.length); // a class's students are inside the class
  const add = <AddStudent api={api} t={t} label={t("add")} added={(uid) => load().then(() => setOpen(uid))} />;
  const list = (
    <>
      {add}
      {followed.length > 0 && <ul className="people">
            {followed.map((s) => (
              <li key={s.uid}>
                <a href={`#/s/${encodeURIComponent(s.uid)}`}>
                  <span className="avatar" aria-hidden>{s.name.slice(0, 1).toUpperCase()}</span>
                  <span className="grow"><b><bdi>{s.name}</bdi></b><small>{gradeName(s.grade, lang, t)}</small></span>
                  <span className="chev" aria-hidden />
                </a>
              </li>
            ))}
          </ul>}
    </>
  );
  return (
    <main className="page">
      <TeacherHome ctx={ctx}><TeacherSchool api={api} t={t} lang={lang} /><details className="followed" open={followed.length > 0}><summary>{t("followed")}</summary>{list}</details></TeacherHome>
      <Foot api={api} t={t} />
    </main>
  );
}

function AddStudent({ api, t, label, added }: { api: Api; t: T; label: string; added: (uid: string) => void }) {
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<Key | null>(null);
  return (
    <form className="add" onSubmit={async (e) => {
      e.preventDefault();
      setBusy(true);
      setError(null);
      try {
        const r = await api.useCode(code.trim());
        setCode("");
        added(r.student);
      } catch (x) {
        const s = (x as ApiError).status;
        setError(s === 0 ? "err_net" : s === 422 ? "err_code" : s === 429 ? "err_many" : "err_any");
      } finally { setBusy(false); }
    }}>
      <label>{label}
        <input dir="ltr" className="code" required minLength={8} maxLength={12} autoComplete="off" autoCapitalize="characters"
          spellCheck={false} placeholder="ABCD2345" value={code} onChange={(e) => setCode(e.target.value)} />
      </label>
      <button className="btn" disabled={busy}>{t("add_btn")}</button>
      {error && <p role="status" className="note bad">{t(error)}</p>}
    </form>
  );
}

// ---------------------------------------------------------------- the school
/** /school: the pages of my school, or the code that opens them. Inside: #/school/<tab>/<id>/<extra>. */
function SchoolDoor({ api, t, lang, session, joined }: { api: Api; t: T; lang: Lang; session: Session; joined: () => void }) {
  const [page, id, tab, extra] = useRoute();
  const [n, setN] = useState(0);
  const me = useMySchool(api.teacher.school, n);
  if (me === undefined) return <Loading t={t} />;
  if (!me) return <SchoolCode api={api} t={t} session={session} joined={() => { setN(n + 1); joined(); }} />;
  if (me.role === "teacher") return <Elsewhere title={me.name} text={t("dr_teacher_text")} href="/teacher" label={t("dr_open_teacher")} />;
  return <SchoolPage ctx={{ api: api.teacher.school, t, lang, me }} tab={page === "school" ? id : "overview"} id={page === "school" ? tab : undefined} extra={extra} />;
}

function SchoolCode({ api, t, session, joined }: { api: Api; t: T; session: Session; joined: () => void }) {
  const [code, setCode] = useState("");
  const [name, setName] = useState(session.name ?? "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  return (
    <form className="code-form" onSubmit={async (e) => {
      e.preventDefault();
      setBusy(true);
      setError(null);
      try { await api.teacher.school.join(code.trim(), name.trim()); joined(); } catch (x) { setError(x as ApiError); setBusy(false); }
    }}>
      <div><h1>{t("dr_code")}</h1><p className="muted">{t("dr_code_text")}</p></div>
      <label>{t("sc_code")}<input className="code" dir="ltr" required minLength={8} maxLength={20} autoComplete="off" autoCapitalize="characters" spellCheck={false} placeholder="ABCD2345" value={code} onChange={(e) => setCode(e.target.value)} /></label>
      {!session.role && <label>{t("dr_name")}<input required minLength={2} maxLength={80} autoComplete="name" value={name} onChange={(e) => setName(e.target.value)} /></label>}
      {error && <p role="alert" className="note bad">{t(error.status === 0 ? "err_net" : error.status === 404 ? "sc_code_wrong" : error.status === 429 ? "err_many" : error.status === 403 ? "sc_paused" : "err_any")}</p>}
      <button className="btn" disabled={busy}>{t("sc_join_go")}</button>
      <p>{t("dr_no_code")} <a className="link" href="#/register">{t("rs_title")}</a></p>
    </form>
  );
}

function TeacherSchool({ api, t, lang }: { api: Api; t: T; lang: Lang }) {
  const [n, setN] = useState(0);
  const me = useMySchool(api.teacher.school, n);
  if (me === undefined) return null;
  return <MySchool api={api.teacher.school} t={t} lang={lang} me={me} changed={async () => setN((x) => x + 1)} />;
}
