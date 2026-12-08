import type { Assignment, BranchRef, ProgramRef, Role, SemesterRef, User } from "../api/types";

export const ROLE_LABELS: Record<Role, string> = { admin: "Admin", faculty: "Faculty", student: "Student" };

export function pluralize(word: string): string {
  return /(s|sh|ch|x|z)$/i.test(word) ? `${word}es` : `${word}s`;
}

/** e.g. "BTECH · CSE · Sem 3" or "BCA · Sem 1". */
export function formatScope(program: ProgramRef | null, branch: BranchRef | null, semester: SemesterRef | null): string {
  if (!program) return "—";
  return [program.code, branch?.code, semester ? `Sem ${semester.number}` : null].filter(Boolean).join(" · ");
}

/** e.g. "BTECH · CSE · all semesters" or "MBA · all specializations · all semesters". */
export function formatAssignment(a: Pick<Assignment, "program" | "branch" | "semester">): string {
  const label = a.program.branch_label;
  const branch = a.branch ? a.branch.code : label ? `all ${pluralize(label.toLowerCase())}` : null;
  const semester = a.semester ? `Sem ${a.semester.number}` : "all semesters";
  return [a.program.code, branch, semester].filter(Boolean).join(" · ");
}

/** Short human description of what a user can access. */
export function describeAccess(user: User): string {
  if (user.role === "admin") return "All programs (administrator)";
  if (user.role === "student") return formatScope(user.program, user.branch, user.semester);
  if (user.assignments.length === 0) return "No teaching assignments yet";
  return user.assignments.map(formatAssignment).join("; ");
}
