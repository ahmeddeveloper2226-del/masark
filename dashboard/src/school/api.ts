import type { Program } from "../stage";
import type { Film } from "../Stage3d";
import type { Call } from "../api";

export type SchoolRole = "admin" | "head" | "teacher";
export interface Department { id: string; name: string; subjects: string[] }
export interface Me { school: string; name: string; role: SchoolRole; paused: boolean; departments: string[]; subjects: string[]; school_departments: Department[]; can_see: string[] | null }
export type Period = "week" | "month" | "term";
interface Agg { classes: number; students: number; results: number; average: number | null; before: number | null; change: number | null }
export interface ClassRow {
  id: string; name: string; teacher: string; subject: string; subject_slug: string; grade: string; students: number; active: number; results: number;
  average: number | null; before: number | null; change: number | null; given: number; handed: number; weak_students: number; attention: boolean;
}
export interface TopicRow { topic_id: string; name: string; subject: string; subject_slug: string; average: number; students: number; weak: number; classes: number; mistake: string | null }
export interface HelpRow { student: string; name: string; class_id: string; class: string; subject: string; average: number | null; before: number | null; weak_topics: number; reasons: ("low" | "falling" | "quiet" | "weak_topics")[] }
export interface Overview {
  school: string; role: SchoolRole; period: Period; start: string; end: string; running: boolean;
  totals: { classes: number; students: number; teachers: number; results: number; average: number | null; before: number | null; given: number; handed: number; need_help: number };
  classes: ClassRow[];
  subjects: (Agg & { subject_slug: string; name: string; mistakes: { mistake: string; count: number }[]; hard: string[] })[];
  teachers: (Agg & { uid: string; name: string; subjects: string[] })[];
  topics: TopicRow[]; need_help: HelpRow[]; trend: { start: string; end: string; average: number | null; results: number }[];
}
export interface Person { uid: string; name: string; role: SchoolRole; departments: string[]; subjects: string[]; joined_at: string; classes: { id: string; name: string; subject_slug: string; grade: string; students: number }[] }
export interface Staff { departments: Department[]; codes: { code: string; role: SchoolRole; departments: string[]; expires_at: string }[]; staff: Person[] }
export interface TopicUnit { id: string; name: string; topics: { id: string; name: string }[] }
export type SessionType = "explain" | "practice" | "test";
export interface Action {
  id: string; title: string; type: SessionType; subject_slug: string; subject_name: string; topic_id: string; topic_name: string; objective: string;
  mode: "classes" | "students" | "weak"; starts_at: string; due_at: string | null; cancelled: boolean; created_at: string;
  state: "waiting" | "open" | "closed" | "cancelled"; classes: number; students: number; done: number;
}
export interface ActionReport extends Action {
  rows: { student: string; name: string; class: string; status: string; score: number | null; before: number | null; after: number | null; now: number | null }[];
  per_class: { id: string; name: string; teacher: string; students: number; started: number; done: number; average: number | null; improved: number; compared: number }[];
  summary: { students: number; started: number; done: number; average: number | null; compared: number; improved: number; before: number | null; after: number | null;
    later_compared: number; later_improved: number; now: number | null; mistakes: { mistake: string; count: number }[]; still_weak: number };
}
export interface Draft {
  audience: "students" | "teachers"; title: string; subject_slug: string | null; topic_id: string | null; topic_name: string; focus: string; objective: string;
  type: SessionType; classes: string[]; mode: "classes" | "weak"; teachers: string[]; starts_at: string | null; due_at: string | null; unclear: string; from_text: string;
}
export interface Training {
  id: string; title: string; subject_slug: string; subject_name: string; topic_id: string | null; focus: string; topic: string; objective: string;
  path: "skill" | "learn"; starts_at: string; due_at: string | null; state: "waiting" | "open" | "closed"; teachers: number; done: number; created_at: string;
}
export interface Judged {
  marks: Record<string, number>; why: Record<string, { say: string; quote: string }>; score: number; strengths: string[]; problems: { say: string; quote: string; fix: string }[];
  measured: { words: number; seconds: number; wpm: number | null; questions: number }; text?: string;
}
export interface Marked { score: number; feedback: string; text?: string; tries?: number; best?: number }
export interface FullLesson { goal: string; ideas: string[]; needs: string[]; hard: string; on: number[] }
export interface Approval {
  knowledge: number; teaching: number; engagement: number; approved: boolean; low: string[]; redo: { lesson: number; stage: string } | null;
  lessons: { knowledge: number; teaching: number; engagement: number }[];
}
export interface TrainingReport extends Training {
  rows: { uid: string; name: string; status: string; score: number | null; asked: number; stage: string | null; step: number; steps: number;
    first?: Judged | null; last?: Judged | null; skills?: Record<string, number>; result?: Approval;
    lessons?: { name: string; test: number | null; tries: number; design: number | null; teaching: number | null; engagement: number | null }[];
    students_before: number | null; students_after: number | null; results_after: number }[];
  summary: { teachers: number; started: number; done: number; average: number | null; questions: number; compared: number; improved: number };
}
export interface Need { uid: string; name: string; topic_id: string; topic: string; subject_slug: string; subject: string; theirs: number; others: number; students: number; gap: number }
export interface MyTraining { id: string; title: string; topic: string; subject_name: string; objective: string; starts_at: string; due_at: string | null; state: string; status: string; score: number | null }
/** A teacher's way through one training; which of the parts are there depends on the path and the stage (services/teacher_paths). */
export interface Run {
  id: string; title: string; topic: string; subject_name: string; objective: string; school: string; path: "skill" | "learn"; status: "open" | "done"; score: number | null;
  stage: string | null; stages: string[]; ready: boolean; can_ask: boolean; chat: { role: "teacher" | "ai"; text: string; at: string }[];
  baseline?: Judged | null; final?: Judged | null; compare?: Marked | null;
  skills?: { key: string; idea: string; steps: string[]; weak: string; strong: string; task: string; weak_one: boolean; animation: Program | Film; done: (Marked & { best: number }) | null }[];
  example?: { title: string; goal: string; say: string; why: string }[];
  sections?: { title: string; goal: string; open: boolean; passed: boolean; done: Judged | null }[];
  at?: number; lessons?: { name: string; unit: string; done: boolean }[];
  map?: { mine: { goal: string; ideas: string; needs: string; hard: string; on: number[] }[]; marks: Marked[]; score: number } | null; full_map?: FullLesson[];
  study?: { parts: { title: string; text: string }[]; state: string; wrong: { say: string; fix: string }[]; tasks: { key: string; q: string; expect?: string; done: Marked | null }[] };
  test?: { questions: { kind: string; q: string; expect?: string }[]; result: { marks: Marked[]; score: number; deep: number; passed: boolean } | null };
  design?: { keys: string[]; result: { marks: Marked[]; score: number; passed: boolean } | null };
  class?: { chat: { role: "teacher" | "student"; text: string }[]; turns: number; least: number; most: number; result: (Judged & { teaching: number; engagement: number }) | null };
  result?: Approval;
}

const e = encodeURIComponent;
export type Form = <V>(path: string, data: FormData) => Promise<V>;
export const schoolApi = (call: Call, form: Form) => ({
  me: () => call<Me>("GET", "/school/me"),
  catalog: () => call<{ subject_slug: string; name_ar: string; name_en: string }[]>("GET", "/subjects/catalog"),
  join: (code: string, full_name = "") => call<Me>("POST", "/school/join", { code, full_name }),
  leave: () => call("POST", "/school/leave"),
  overview: (period: Period, on?: string) => call<Overview>("GET", `/school/overview?period=${period}${on ? `&on=${on}` : ""}`),
  oneClass: (cid: string) => call<{ id: string; name: string; teacher: string; subject_slug: string; grade: string; overview: { students: { student: string; name: string; level: number | null; recent: number | null; change: number | null; weak: number; reasons?: string[] }[] } }>("GET", `/school/classes/${e(cid)}`),
  takeOut: (cid: string) => call("DELETE", `/school/classes/${e(cid)}`),
  staff: () => call<Staff>("GET", "/school/staff"),
  newCode: (role: SchoolRole, departments: string[]) => call<{ code: string }>("POST", "/school/codes", { role, departments }),
  dropCode: (code: string) => call("DELETE", `/school/codes/${e(code)}`),
  departments: (list: Partial<Department>[]) => call<Department[]>("PUT", "/school/departments", list),
  setPerson: (uid: string, body: Partial<Pick<Person, "role" | "departments" | "subjects">>) => call("PATCH", `/school/staff/${e(uid)}`, body),
  removePerson: (uid: string) => call("DELETE", `/school/staff/${e(uid)}`),
  topics: (slug: string, grade: string) => call<TopicUnit[]>("GET", `/school/subjects/${e(slug)}/topics?grade=${e(grade)}`),
  actions: () => call<Action[]>("GET", "/school/actions"),
  act: (body: object) => call<Action>("POST", "/school/actions", body),
  draft: (text: string) => call<Draft>("POST", "/school/actions/draft", { text }),
  action: (id: string) => call<ActionReport>("GET", `/school/actions/${e(id)}`),
  cancelAction: (id: string) => call("DELETE", `/school/actions/${e(id)}`),
  trainings: () => call<Training[]>("GET", "/school/trainings"),
  train: (body: object) => call<Training>("POST", "/school/trainings", body),
  training: (id: string) => call<TrainingReport>("GET", `/school/trainings/${e(id)}`),
  deleteTraining: (id: string) => call("DELETE", `/school/trainings/${e(id)}`),
  needs: () => call<{ days: number; suggestions: Need[] }>("GET", "/school/needs"),
  linkClass: (cid: string, on: boolean) => call<{ school: string }>("PUT", `/teacher/classes/${e(cid)}/school`, { on }),
  myTrainings: () => call<MyTraining[]>("GET", "/teacher/trainings"),
  openTraining: (id: string) => call<Run>("GET", `/teacher/trainings/${e(id)}`),
  ask: (id: string, text: string) => call<Run>("POST", `/teacher/trainings/${e(id)}/ask`, { text }),
  step: (id: string, what: string, data: object) => call<Run>("POST", `/teacher/trainings/${e(id)}/step`, { do: what, ...data }),
  trainingVisual: (id: string, text: string) => call<{ animation: Program | Film | null }>("POST", `/teacher/trainings/${e(id)}/visual`, { text }),
  trainingSpeech: (id: string, file: Blob, name: string) => { const data = new FormData(); data.append("file", file, name); return form<{ text: string }>(`/teacher/trainings/${e(id)}/speech`, data); },
});
export type SchoolApi = ReturnType<typeof schoolApi>;
