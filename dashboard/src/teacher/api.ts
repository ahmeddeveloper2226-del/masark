import { schoolApi } from "../school/api";
import type { Call } from "../api";
import type { Status } from "../api";

export type QType = "choice" | "truefalse" | "short" | "long" | "file"; // file: the uploaded sheet itself
export type Level = "easy" | "medium" | "hard";
export interface ClassInfo { school?: string;
  id: string; name: string; subject_slug: string; subject_name: string; color: string; grade: string; lang: "ar" | "en";
  upload_days: number[]; offline_days: number[]; groups: { id: string; name: string }[]; open: boolean;
}
export interface HomeData { code: string; unread: number; classes: (ClassInfo & { students: number; to_check: number })[] }
export interface Member { student: string; name: string; group: string | null; joined_at: string; unread: number }
export interface Lecture { id: string; type: "online" | "offline"; lecture_date: string; title: string | null; url: string | null; duration_min: number | null; homework_min: number | null; topics: { id: string; name: string }[] }
export interface ClassData extends ClassInfo { code: string; members: Member[]; lectures: Lecture[] }
export interface Target { type: "class" | "group" | "students"; group?: string | null; students?: string[] }
export interface Question { id: string; type: QType; q: string; choices: string[]; answer: string; scheme: string; marks: number; topic_id: string | null; difficulty: Level }
export interface WorkFile { id: string; type: string; name: string; size: number; url: string }
export interface WorkSummary {
  id: string; kind: "homework" | "exam"; title: string; status: "draft" | "sent"; starts_at: string | null; due_at: string | null; minutes: number | null;
  target: Target; total: number | null; count: number; file_count: number; students: number; handed_in: number; to_check: number; returned: number; average: number | null;
}
export interface Work extends WorkSummary { class_id: string; subject_slug: string; subject_name: string; note: string; questions: Question[]; files: WorkFile[]; file_marks: number | null; file_topic: string | null; from_partner: string | null; lecture_id: string | null; reading: "reading" | "failed" | "unreadable" | null }
export type SheetStatus = "none" | "open" | "submitted" | "checked" | "returned";
export interface Results {
  students: { student: string; name: string; status: SheetStatus; late: boolean; marks: number | null; waiting: boolean; unsure: number }[];
  questions: { id: string; average: number | null; full: number; answers: number; mistake: string | null }[];
}
export interface Sheet {
  student: string; name: string; status: SheetStatus; late: boolean; photos: number; comment: string; waiting: boolean;
  questions: (Question & { said: string; got: number | null; feedback: string; mistake: string | null; sure: boolean | null })[];
}
export interface StudentRow {
  student: string; name: string; group: string | null; level: number | null; weak: number; recurring: number; resolved: number; recent: number | null;
  change: number | null; given: number; missing: number; needs_help: ("recurring" | "low" | "falling" | "missing" | "quiet")[];
}
export interface Overview {
  summary: { students: number; with_results: number; level: number | null; recent: number | null; change: number | null; needs_help: number };
  students: StudentRow[]; topics: { topic_id: string; name: string; students: number; average: number; weak: number; resolved: number }[];
  mistakes: { topic_id: string; name: string; mistake: string; count: number; students: number }[];
  weeks: { week: string; average: number | null; results: number }[];
  sessions: { tasks: number; finished: number; compared: number; improved: number; before: number | null; after: number | null }; at: string;
}
export type SessionType = "explain" | "practice" | "test";
export interface AiSession { id: string; type: SessionType; objective: string; topic_id: string; topic_name: string; target: Target; starts_at: string; due_at: string | null; state: "waiting" | "open" | "closed"; students: number; done: number }
interface Point { status: Status | null; estimate: number | null }
export interface SessionReport extends Omit<AiSession, "students" | "done"> {
  students: { student: string; name: string; status: "none" | "open" | "done"; answered: number; total: number; score: number | null; before: Point | null; after: Point | null;
    answers: { question: string; answer: string; verdict: "correct" | "partial" | "wrong"; feedback: string; mistake: string | null }[] }[];
  summary: { students: number; started: number; done: number; average: number | null; compared: number; improved: number; before: number | null; after: number | null; mistakes: { mistake: string; count: number }[]; still_weak: string[] };
}
export interface Message { id: string; text: string; at: string; group?: string | null; from?: "teacher" | "student" }
export interface ReportData {
  level: number | null; recent: number | null; change: number | null; weak: number; resolved: number; given?: number; missing?: number;
  topics: { name: string; status: Status; estimate: number | null; first: number | null; count: number }[];
  results: { title: string; kind: string; source: string; at: string; score: number | null; marks: number | null; max_marks: number | null }[];
  mistakes: { mistake: string; count: number }[];
  sessions: { topic: string; type: SessionType; score: number | null; before: number | null; after: number | null; at: string }[];
}
export interface SavedReport { id: string; comment: string; at: string; share_student: boolean; share_parents: boolean; data: ReportData }
export interface SharedReport { id: string; name: string; teacher_name: string; class_name: string; subject_name: string; data: ReportData; comment: string; at: string }
export interface FoundTopic { found: "list" | "new" | "other" | "unclear"; topic: { id: string; name: string } | null; about: string }
export interface TopicUnit { id: string; name: string; topics: { id: string; name: string }[] }
export interface CatalogSubject { subject_slug: string; name_ar: string; name_en: string }

export interface ClassPost {
  id: string; kind: string; lesson: string; text: string; topic_name: string | null; created_at: string; helpful_count: number; hidden: boolean; hidden_by_me: boolean;
  author: { name: string }; attachments: { id: string; type: string; name: string; url: string }[]; reports: Record<string, number>;
  pick: { teacher: string } | null; correction: { teacher: string; text: string } | null;
  comments: { id: string; text: string; author_name: string; hidden: boolean; is_answer: boolean; reports: Record<string, number> }[];
}
export interface ClassCommunity { posts: ClassPost[]; to_look: number; contributors: { name: string; posts: number; helpful: number; picked: number }[] }
export interface Ranked { rank: number; student: string; name: string; score: number }
export interface Moved { student: string; name: string; now: number; old: number; change: number }
export interface ClassReport {
  start: string; end: string; running: boolean; students: number; active: number; results: number; average: number | null; before: number | null;
  given: number; handed: number; sessions: number; improved: Moved[]; falling: Moved[]; quiet: string[];
  topics: { topic_id: string; name: string; average: number; students: number; of: number }[];
  new_weak: { topic_id: string; name: string; students: number }[]; fixed: { topic_id: string; name: string; students: number }[];
  mistakes: { mistake: string; count: number }[]; questions: { question: string; average: number; answers: number }[];
}
export interface PartnerClass {
  enabled: boolean; name: { ar: string; en: string }; connected: boolean; since: string | null;
  members: { student: string; name: string; taken: boolean }[];
  rows: { id: string; name: string; state: "teacher" | "student" | "active" | "declined"; student: string | null; suggested: string | null }[];
}
export interface Order {
  id: string; service: "materials" | "assistants"; kind: string; state: "sent" | "accepted" | "working" | "delivered" | "active" | "ended" | "declined" | "cancelled";
  message: string; works: string[]; created_at: string; spec: { topic_names?: string[]; tasks?: string[] };
  team: { assistants: { name: string; role: string }[]; office_hours: { day: number; from: string; to: string }[]; contact: string } | null;
}
export interface OrderPage { name: { ar: string; en: string }; materials: boolean; assistants: boolean; orders: Order[] }
export interface InboxItem { id: string; kind: string; title: string; body: string; seen: boolean; at: string }

const e = encodeURIComponent;

export const teacherApi = (call: Call, form: <T>(path: string, data: FormData) => Promise<T>, blob: (path: string) => Promise<Blob>) => ({
  home: () => call<HomeData>("GET", "/teacher"),
  catalog: () => call<CatalogSubject[]>("GET", "/subjects/catalog"),
  school: schoolApi(call, form),
  topics: (subject: string, grade: string) => call<{ units: TopicUnit[] }>("GET", `/curriculum/${e(subject)}?grade=${e(grade)}`).then((r) => r.units),
  findTopic: (cid: string, text: string, as_it_is: boolean) => call<FoundTopic>("POST", `/teacher/classes/${e(cid)}/topics`, { text, as_it_is }),
  bookPage: (cid: string, file: File) => {
    const data = new FormData();
    data.append("photo", file);
    return form<{ notes: string }>(`/teacher/classes/${e(cid)}/book-page`, data).then((r) => r.notes);
  },
  createClass: (body: object) => call<ClassInfo>("POST", "/teacher/classes", body),
  class: (id: string) => call<ClassData>("GET", `/teacher/classes/${e(id)}`),
  editClass: (id: string, body: object) => call<ClassInfo>("PATCH", `/teacher/classes/${e(id)}`, body),
  deleteClass: (id: string) => call("DELETE", `/teacher/classes/${e(id)}`),
  overview: (id: string, fresh = false) => call<Overview>("GET", `/teacher/classes/${e(id)}/overview${fresh ? "?fresh=true" : ""}`),
  setGroup: (id: string, uid: string, group: string | null) => call("PUT", `/teacher/classes/${e(id)}/members/${e(uid)}`, { group }),
  takeOut: (id: string, uid: string) => call("DELETE", `/teacher/classes/${e(id)}/members/${e(uid)}`),
  saveLecture: (id: string, body: object, lid?: string) => call(lid ? "PUT" : "POST", `/teacher/classes/${e(id)}/lectures${lid ? `/${lid}` : ""}`, body),
  deleteLecture: (id: string, lid: string) => call("DELETE", `/teacher/classes/${e(id)}/lectures/${lid}`),

  workList: (id: string) => call<WorkSummary[]>("GET", `/teacher/classes/${e(id)}/work`),
  newWork: (id: string, kind: string, title: string) => call<Work>("POST", `/teacher/classes/${e(id)}/work`, { kind, title }),
  writeQuestions: (id: string, body: object) => call<{ questions: Question[] }>("POST", `/teacher/classes/${e(id)}/questions`, body).then((r) => r.questions),
  work: (id: string) => call<Work>("GET", `/teacher/work/${e(id)}`),
  saveWork: (id: string, body: object) => call<Work>("PUT", `/teacher/work/${e(id)}`, body),
  deleteWork: (id: string) => call("DELETE", `/teacher/work/${e(id)}`),
  sendWork: (id: string) => call<Work>("POST", `/teacher/work/${e(id)}/send`),
  fillAnswers: (id: string, questions: Question[]) => call<{ questions: Question[] }>("POST", `/teacher/work/${e(id)}/answers`, { questions }).then((r) => r.questions),
  photos: (id: string, what: "questions" | "key", files: File[]) => {
    const data = new FormData();
    data.append("what", what);
    files.forEach((f) => data.append("photos", f));
    return form<Work>(`/teacher/work/${e(id)}/photos`, data);
  },
  addFile: (id: string, file: File) => {
    const data = new FormData();
    data.append("file", file);
    return form<Work>(`/teacher/work/${e(id)}/files`, data);
  },
  dropFile: (id: string, fid: string) => call<Work>("DELETE", `/teacher/work/${e(id)}/files/${e(fid)}`),
  orders: (cid: string) => call<OrderPage>("GET", `/teacher/classes/${e(cid)}/orders`),
  order: (cid: string, body: object) => call<OrderPage>("POST", `/teacher/classes/${e(cid)}/orders`, body),
  cancelOrder: (id: string) => call("DELETE", `/teacher/orders/${e(id)}`),
  results: (id: string) => call<Results>("GET", `/teacher/work/${e(id)}/results`),
  approveAll: (id: string) => call<{ returned: number; left: number }>("POST", `/teacher/work/${e(id)}/approve-all`),
  sheet: (id: string, uid: string) => call<Sheet>("GET", `/teacher/work/${e(id)}/students/${e(uid)}`),
  approve: (id: string, uid: string, body: object) => call<Sheet>("PUT", `/teacher/work/${e(id)}/students/${e(uid)}`, body),
  reopen: (id: string, uid: string) => call("POST", `/teacher/work/${e(id)}/students/${e(uid)}/reopen`),
  sheetPhoto: (id: string, uid: string, n: number) => blob(`/teacher/work/${e(id)}/students/${e(uid)}/photos/${n}`),

  sessions: (id: string) => call<AiSession[]>("GET", `/teacher/classes/${e(id)}/sessions`),
  newSession: (id: string, body: object) => call<AiSession>("POST", `/teacher/classes/${e(id)}/sessions`, body),
  session: (id: string) => call<SessionReport>("GET", `/teacher/sessions/${e(id)}`),
  deleteSession: (id: string) => call("DELETE", `/teacher/sessions/${e(id)}`),

  community: (id: string) => call<ClassCommunity>("GET", `/teacher/classes/${e(id)}/community`),
  moderate: (id: string, pid: string, action: string, text: string, comment_id?: string) =>
    call<ClassCommunity>("POST", `/teacher/classes/${e(id)}/community/${e(pid)}`, { action, text, comment_id }),
  ranking: (id: string, by: "progress" | "community") => call<Ranked[]>("GET", `/teacher/classes/${e(id)}/ranking?by=${by}`),
  classReport: (id: string, period: "week" | "month", on?: string) => call<ClassReport>("GET", `/teacher/classes/${e(id)}/report?period=${period}${on ? `&on=${on}` : ""}`),
  partner: (id: string) => call<PartnerClass>("GET", `/teacher/classes/${e(id)}/partners/sahahly`),
  partnerCode: (id: string) => call<{ code: string }>("POST", `/teacher/classes/${e(id)}/partners/sahahly/code`),
  partnerMatch: (id: string, row: string, student: string | null) => call<PartnerClass>("PUT", `/teacher/classes/${e(id)}/partners/sahahly/rows/${e(row)}`, { student }),
  partnerEnd: (id: string) => call("DELETE", `/teacher/classes/${e(id)}/partners/sahahly`),
  inbox: () => call<{ items: InboxItem[]; unseen: number }>("GET", "/users/me/inbox"),
  inboxSeen: () => call("POST", "/users/me/inbox/seen"),

  classMessages: (id: string) => call<Message[]>("GET", `/teacher/classes/${e(id)}/messages`),
  tellClass: (id: string, text: string, group: string | null) => call<Message>("POST", `/teacher/classes/${e(id)}/messages`, { text, group }),
  thread: (uid: string) => call<Message[]>("GET", `/teacher/messages/${e(uid)}`),
  tellStudent: (uid: string, text: string) => call<Message>("POST", `/teacher/messages/${e(uid)}`, { text }),

  report: (id: string, uid: string) => call<{ name: string; data: ReportData; saved: SavedReport[] }>("GET", `/teacher/classes/${e(id)}/members/${e(uid)}/report`),
  saveReport: (id: string, uid: string, body: object) => call("POST", `/teacher/classes/${e(id)}/members/${e(uid)}/reports`, body),
  deleteReport: (id: string) => call("DELETE", `/teacher/reports/${e(id)}`),
});
export type TeacherApi = ReturnType<typeof teacherApi>;
