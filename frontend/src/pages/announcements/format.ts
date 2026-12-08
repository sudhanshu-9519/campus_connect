import type { Announcement, AnnouncementState } from "../../api/types";
import { pluralize } from "../../auth/format";

export const STATE_LABELS: Record<AnnouncementState, string> = {
  active: "Live",
  scheduled: "Scheduled",
  draft: "Draft",
  expired: "Expired",
  archived: "Archived",
};

/** "Everyone", "BTECH · all branches · all semesters", "BTECH · CSE · Sem 3" … */
export function formatAnnouncementAudience(a: Pick<Announcement, "program" | "branch" | "semester">): string {
  if (!a.program) return "Everyone";
  const label = a.program.branch_label;
  const branch = a.branch ? a.branch.code : label ? `all ${pluralize(label.toLowerCase())}` : null;
  const semester = a.semester ? `Sem ${a.semester.number}` : "all semesters";
  return [a.program.code, branch, semester].filter(Boolean).join(" · ");
}

const dateTimeFmt = new Intl.DateTimeFormat(undefined, { day: "numeric", month: "short", year: "numeric", hour: "numeric", minute: "2-digit" });
export const formatDateTime = (iso: string) => dateTimeFmt.format(new Date(iso));

/** ISO (UTC) → value for <input type="datetime-local"> in the viewer's timezone. */
export function toLocalInput(iso: string | null): string {
  if (!iso) return "";
  const d = new Date(iso);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

/** <input type="datetime-local"> value (local time) → ISO UTC string for the API. */
export function fromLocalInput(value: string): string {
  return new Date(value).toISOString();
}
