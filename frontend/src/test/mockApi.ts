import { vi } from "vitest";
import type { Program, User } from "../api/types";

export function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

type Handler = (init: RequestInit & { url: string }) => Response | Promise<Response>;

/** Mock fetch by "METHOD /path" (query string ignored). Unmatched calls return 404. */
export function mockApi(routes: Record<string, Handler | Response | object>) {
  const calls: { method: string; path: string; body: unknown; headers: Record<string, string> }[] = [];
  const spy = vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init = {}) => {
    const url = String(input);
    const path = url.replace(/^\/api/, "").split("?")[0];
    const method = (init.method ?? "GET").toUpperCase();
    calls.push({
      method,
      path,
      body: init.body ? JSON.parse(String(init.body)) : undefined,
      headers: (init.headers ?? {}) as Record<string, string>,
    });
    const route = routes[`${method} ${path}`];
    if (route === undefined) return json({ detail: "Not found" }, 404);
    if (typeof route === "function") return (route as Handler)({ ...init, url });
    if (route instanceof Response) return route.clone();
    return json(route);
  });
  return { spy, calls };
}

const base = { is_active: true, assignments: [], created_at: "2026-01-01T00:00:00Z", updated_at: "2026-01-01T00:00:00Z" };
const BTECH_REF = { id: 1, code: "BTECH", name: "Bachelor of Technology", branch_label: "Branch" };

export const STUDENT: User = {
  ...base,
  id: 10,
  full_name: "Sahil CSE Student",
  email: "student.cse@campus.local",
  role: "student",
  program: BTECH_REF,
  branch: { id: 1, code: "CSE", name: "Computer Science and Engineering" },
  semester: { id: 3, number: 3 },
};

export const FACULTY: User = {
  ...base,
  id: 20,
  full_name: "Farhan CSE Faculty",
  email: "faculty.cse@campus.local",
  role: "faculty",
  program: null,
  branch: null,
  semester: null,
  assignments: [{ id: 1, program: BTECH_REF, branch: { id: 1, code: "CSE", name: "Computer Science and Engineering" }, semester: null }],
};

export const ADMIN: User = {
  ...base,
  id: 1,
  full_name: "Asha Admin",
  email: "admin@campus.local",
  role: "admin",
  program: null,
  branch: null,
  semester: null,
};

export const PROGRAMS: Program[] = [
  {
    id: 1,
    code: "BTECH",
    name: "Bachelor of Technology",
    branch_mode: "required",
    branch_label: "Branch",
    is_active: true,
    branches: [
      { id: 1, code: "CSE", name: "Computer Science and Engineering", is_active: true },
      { id: 2, code: "ECE", name: "Electronics and Communication Engineering", is_active: true },
    ],
    semesters: [
      { id: 1, number: 1, is_active: true },
      { id: 3, number: 3, is_active: true },
    ],
  },
  {
    id: 2,
    code: "BCA",
    name: "Bachelor of Computer Applications",
    branch_mode: "none",
    branch_label: null,
    is_active: true,
    branches: [],
    semesters: [{ id: 20, number: 1, is_active: true }],
  },
];

export const HEALTH = { status: "ok", database: "ok", version: "0.2.0" };
export const UNAUTHENTICATED = () => json({ detail: "Please sign in to continue." }, 401);
