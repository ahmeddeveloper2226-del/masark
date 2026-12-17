import type { Call, Scope, Status } from "../api";

export type ChildState = "good" | "watch" | "attention" | "new";
export interface Child {
  uid: string; name: string; grade: string; scopes: Scope[]; state: ChildState; reasons: string[];
  average: number | null; change: number | null; unfinished: number | null; weak: number | null;
}
export interface Alert {
  id: string; student: string; name: string; kind: string; tone: "bad" | "good" | "info"; text: string; seen: boolean; at: string;
  report: { period: Period; on: string } | null;
}
export interface AlertSettings { missed: boolean; changes: boolean; reports: boolean }
export interface FamilyHome { name: string; children: Child[]; alerts: Alert[]; unseen: number; settings: AlertSettings }
export interface Task { type: "lecture" | "homework" | "exam" | "session" | "final"; title: string; subject_name: string }
export interface Trained {
  topic_id: string; name: string; subject_name: string; sessions: number; score: number | null; last_at: string; by_teacher: boolean;
  before: number | null; now: number | null; outcome: "fixed" | "better" | "same" | "waiting"; test_on: string | null;
}
export interface ChildNow extends Child {
  today: string;
  late: (Task & { due: string; from_teacher: boolean })[];
  upcoming: (Task & { day: string })[];
  weeks: { week: string; average: number | null; results: number }[] | null;
  training: Trained[] | null;
}
export type Period = "week" | "month";
interface TopicLine { topic_id: string; name: string; subject_name: string; estimate: number | null; status?: Status }
/** A part that was not shared is null. */
export interface Report {
  period: Period; start: string; end: string; running: boolean; days: number; advice: string[];
  lectures: number | null; handed: number | null; sessions?: number;
  missed: Task[] | null; late_homework: { title: string; subject_name: string }[] | null;
  average: number | null; before: number | null;
  subjects?: { subject_slug: string; subject_name: string; now: number; old: number | null; results: number }[];
  results: { title: string; kind: string; source: string; subject_name: string; at: string; score: number; marks: number | null; max_marks: number | null }[] | null;
  mistakes: { mistake: string; count: number }[] | null; history: { start: string; average: number | null; results: number }[] | null;
  hardest: { question: string; subject_name: string; topic: string | null; lost: number; out_of: number | null }[] | null;
  new_weak: TopicLine[] | null; fixed: TopicLine[] | null; open: TopicLine[] | null; training: Trained[] | null;
}

export const familyApi = (call: Call) => ({
  home: () => call<FamilyHome>("GET", "/family"),
  child: (uid: string) => call<ChildNow>("GET", `/family/${encodeURIComponent(uid)}`),
  report: (uid: string, period: Period, on?: string, subject?: string) =>
    call<Report>("GET", `/family/${encodeURIComponent(uid)}/report?${new URLSearchParams({ period, ...(on ? { on } : {}), ...(subject ? { subject } : {}) })}`),
  seen: () => call("POST", "/family/alerts/seen"),
  settings: (s: Partial<AlertSettings>) => call<AlertSettings>("PUT", "/family/settings", s),
});
