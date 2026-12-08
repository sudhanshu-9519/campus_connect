import type { DocumentItem } from "../../api/types";

export { CATEGORY_LABELS } from "../../components/ui";

export function formatBytes(n: number): string {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(n < 10 * 1024 ? 1 : 0)} KB`;
  return `${(n / (1024 * 1024)).toFixed(1)} MB`;
}

const dateFmt = new Intl.DateTimeFormat(undefined, { day: "numeric", month: "short", year: "numeric" });
export const formatDate = (iso: string) => dateFmt.format(new Date(iso));

/** Who the document is for, e.g. "BTECH · CSE · Sem 3" or "BCA · all semesters". */
export function formatAudience(d: Pick<DocumentItem, "program" | "branch" | "semester">): string {
  const label = d.program.branch_label;
  const branch = d.branch ? d.branch.code : label ? `all ${label.toLowerCase()}${label.endsWith("ch") ? "es" : "s"}` : null;
  const semester = d.semester ? `Sem ${d.semester.number}` : "all semesters";
  return [d.program.code, branch, semester].filter(Boolean).join(" · ");
}

/** Current academic year in "2025-26" form (Indian academic years start in July). */
export function currentAcademicYear(now = new Date()): string {
  const start = now.getMonth() >= 6 ? now.getFullYear() : now.getFullYear() - 1;
  return `${start}-${String((start + 1) % 100).padStart(2, "0")}`;
}
