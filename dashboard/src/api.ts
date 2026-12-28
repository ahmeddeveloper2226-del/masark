import type { Account } from "./auth";
import { ownerApi } from "./owner/api";
import { familyApi } from "./parent/api";
import { teacherApi, type SharedReport } from "./teacher/api";

export type Scope = "progress" | "results" | "plan";
export type Status = "recurring" | "weak" | "improving" | "ok" | "resolved" | "strong";

export interface Session { uid: string; role: string | null; onboarding_completed: boolean; language: "ar" | "en"; name: string | null; owner?: boolean }
export interface Student { uid: string; name: string; grade: string; scopes: Scope[]; subjects: string[]; since: string }
export interface Topic {
  topic_id: string; name: string; subject_slug: string; subject_name: string; color: string; status: Status;
  estimate: number | null; count: number; confidence: "low" | "medium" | "high"; teacher_verified: boolean;
  history: { status: Status; at: string; estimate: number }[];
}
export interface Item { question: string; answer?: string; feedback: string; verdict: "correct" | "partial" | "wrong"; marks: number | null; max_marks: number | null }
export interface Assessment {
  id: string; kind: string; source: string; verified: string; title: string; subject_name: string; at: string;
  score: number | null; marks: number | null; max_marks: number | null; count: number; items: Item[];
}
export interface Academic {
  subjects: { subject_slug: string; subject_name: string; color: string; level: number; topics: number; needs_work: number; resolved: number }[];
  needs_work: Topic[]; resolved: Topic[]; topics: Topic[]; recent: Assessment[];
}
export interface Progress {
  name: string; grade: string;
  progress: { total: number; completed: number; percent: number; subjects: { subject_slug: string; subject_name: string; color_accent: string; total: number; completed: number; percent: number }[] };
  behind: { behind: boolean; overdue_items: number; overdue_minutes: number; oldest_days: number };
}
export interface Plan {
  has_plan: boolean; today: string;
  tasks: { id: string; day: string; subject_name: string; lecture_title: string; kind: "watch" | "homework" | "training" | "recheck"; estimated_minutes: number; is_done: boolean }[];
}

export interface Homework {
  counts: { late: number; stuck: number; doing: number; todo: number; done: number };
  open: HomeworkItem[]; done: HomeworkItem[];
}
export interface HomeworkItem { lecture_id: string; lecture_title: string; subject_name: string; status: "todo" | "doing" | "stuck" | "done" | "checked"; late: boolean; due: string | null; score: number | null }
export interface Event { type: "result" | "topic" | "lecture"; at: string; title: string; subject_name: string; kind?: string; status?: Status; score?: number | null; id: string }
export interface PaperSummary {
  id: string; status: "reading" | "review" | "confirmed" | "failed"; kind: string; title: string; subject_name: string; at: string; pages: number;
  verified: string | null; marks: number | null; max_marks: number | null;
}
export interface PaperItem {
  key: string; number: string | null; question: string; answer: string; marks: number | null; max_marks: number | null; read_marks: number | null;
  note: string; mistake: string | null; topics: { id: string; name: string }[];
}
export interface Paper extends PaperSummary { items: PaperItem[] }

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

export type Call = <T>(method: string, path: string, body?: unknown) => Promise<T>;

/** status 0 = the server could not be reached. */
export function client(account: Account) {
  async function send(method: string, path: string, body?: BodyInit, type?: string): Promise<Response> {
    let r: Response;
    try {
      r = await fetch(`/api/v1${path}`, { method, headers: { Authorization: `Bearer ${await account.token()}`, "X-Masark-Side": "staff", ...(type ? { "Content-Type": type } : {}) }, body });
    } catch {
      throw new ApiError(0, "network");
    }
    if (!r.ok) throw new ApiError(r.status, (await r.json().catch(() => null))?.detail ?? "error");
    return r;
  }
  async function call<T>(method: string, path: string, body?: unknown): Promise<T> {
    return (await send(method, path, body ? JSON.stringify(body) : undefined, body ? "application/json" : undefined)).json();
  }
  const blob = async (path: string) => (await send("GET", path)).blob();
  return {
    session: () => call<Session>("POST", "/auth/session"),
    setRole: (role: string, full_name: string) => call("POST", "/me/role", { role, full_name }),
    setLanguage: (language: string) => call("PATCH", "/users/me", { language }),
    students: () => call<Student[]>("GET", "/links"),
    useCode: (code: string) => call<{ student: string }>("POST", "/links", { code }),
    unfollow: (uid: string) => call("DELETE", `/me/access/${encodeURIComponent(uid)}`),
    deleteAccount: () => call("DELETE", "/users/me"),
    progress: (uid: string) => call<Progress>("GET", `/students/${encodeURIComponent(uid)}/progress`),
    academic: (uid: string) => call<Academic>("GET", `/students/${encodeURIComponent(uid)}/academic`),
    plan: (uid: string) => call<Plan>("GET", `/students/${encodeURIComponent(uid)}/plan`),
    homework: (uid: string) => call<Homework>("GET", `/students/${encodeURIComponent(uid)}/homework`),
    timeline: (uid: string) => call<Event[]>("GET", `/students/${encodeURIComponent(uid)}/timeline?limit=40`),
    papers: (uid: string) => call<PaperSummary[]>("GET", `/students/${encodeURIComponent(uid)}/papers`),
    paper: (uid: string, id: string) => call<Paper>("GET", `/students/${encodeURIComponent(uid)}/papers/${id}`),
    confirmPaper: (uid: string, id: string, items: unknown[]) => call<Paper>("PUT", `/students/${encodeURIComponent(uid)}/papers/${id}`, { items }),
    photo: (uid: string, id: string, n: number) => blob(`/students/${encodeURIComponent(uid)}/papers/${id}/photos/${n}`),
    sharedReports: (uid: string) => call<SharedReport[]>("GET", `/students/${encodeURIComponent(uid)}/reports`),
    family: familyApi(call),
    owner: ownerApi(call),
    teacher: teacherApi(call, async <T,>(path: string, data: FormData) => (await send("POST", path, data)).json() as Promise<T>, blob),
  };
}
export type Api = ReturnType<typeof client>;
