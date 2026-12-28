import { ApiError, type Call } from "../api";

export interface Ask { school: string; city: string; person: string; job: string; phone: string; note: string; website: string }
export interface SchoolRequest extends Omit<Ask, "website"> { id: string; status: "new" | "refused"; created_at: string; decided_at: string | null }
export interface OwnedSchool {
  id: string; name: string; city: string; contact: { person: string; job: string; phone: string } | null; paused: boolean; created_at: string;
  admins: number; staff: number; classes: number; students: number; code: { code: string; expires_at: string } | null;
}
export interface Desk { waiting: SchoolRequest[]; refused: SchoolRequest[]; schools: OwnedSchool[] }

const e = encodeURIComponent;
/** Only the owner of Masark gets an answer; for everybody else these addresses do not exist. */
export const ownerApi = (call: Call) => ({
  desk: () => call<Desk>("GET", "/owner/schools"),
  add: (name: string, city: string) => call<OwnedSchool>("POST", "/owner/schools", { name, city }),
  approve: (id: string) => call<OwnedSchool>("POST", `/owner/school-requests/${e(id)}/approve`),
  refuse: (id: string) => call("POST", `/owner/school-requests/${e(id)}/refuse`),
  newCode: (id: string) => call<OwnedSchool>("POST", `/owner/schools/${e(id)}/code`),
  pause: (id: string, on: boolean) => call<OwnedSchool>("PUT", `/owner/schools/${e(id)}/paused`, { on }),
});
export type OwnerApi = ReturnType<typeof ownerApi>;

/** Without an account. */
export async function askToJoin(form: Ask): Promise<void> {
  const r = await fetch("/api/v1/school-requests", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(form) })
    .catch(() => { throw new ApiError(0, "network"); });
  if (!r.ok) throw new ApiError(r.status, (await r.json().catch(() => null))?.detail ?? "error");
}
