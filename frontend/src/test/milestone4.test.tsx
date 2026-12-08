import { act, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import indexHtml from "../../index.html?raw";
import type { Announcement, DocumentOptions } from "../api/types";
import { THEME_STORAGE_KEY } from "../theme/ThemeContext";
import { ADMIN, FACULTY, HEALTH, json, mockApi, PROGRAMS, STUDENT } from "./mockApi";
import { renderAt } from "./render";

// --- matchMedia stub (jsdom has none) --------------------------------------------------

let osDark = false;
const listeners = new Set<() => void>();
function setOsDark(v: boolean) {
  osDark = v;
  listeners.forEach((l) => l());
}

beforeEach(() => {
  osDark = false;
  listeners.clear();
  localStorage.clear();
  document.documentElement.removeAttribute("data-theme");
  window.matchMedia = vi.fn().mockImplementation((query: string) => ({
    get matches() {
      return query.includes("dark") && osDark;
    },
    media: query,
    addEventListener: (_: string, l: () => void) => listeners.add(l),
    removeEventListener: (_: string, l: () => void) => listeners.delete(l),
  })) as unknown as typeof window.matchMedia;
});

// --- Fixtures ----------------------------------------------------------------------------

const BTECH = { id: 1, code: "BTECH", name: "Bachelor of Technology", branch_label: "Branch" };

function ann(overrides: Partial<Announcement> = {}): Announcement {
  return {
    id: 1,
    title: "Lab moved to Lab 3",
    body: "From this week the lab meets in Lab 3.\nBring your ID.",
    program: BTECH,
    branch: { id: 1, code: "CSE", name: "Computer Science and Engineering" },
    semester: { id: 3, number: 3 },
    status: "published",
    state: "active",
    publish_at: "2026-11-20T04:30:00Z",
    expires_at: null,
    author: { id: 20, full_name: "Farhan CSE Faculty" },
    updated_by: null,
    created_at: "2026-11-20T04:30:00Z",
    updated_at: "2026-11-20T04:30:00Z",
    can_manage: false,
    ...overrides,
  };
}

const list = (items: Announcement[]) => ({ items, total: items.length, limit: 20, offset: 0 });

const OPTIONS: DocumentOptions = {
  programs: [
    {
      id: 1,
      code: "BTECH",
      name: "Bachelor of Technology",
      branch_mode: "required",
      branch_label: "Branch",
      branches: [{ id: 1, code: "CSE", name: "Computer Science and Engineering" }],
      semesters: [{ id: 3, number: 3 }],
      manage_all_branches: false,
      manage_all_semesters: true,
    },
  ],
  subjects: [],
  categories: [],
  file_types: [],
  academic_years: [],
  upload: { max_bytes: 1024, extensions: ["pdf"] },
};

// --- Theme -------------------------------------------------------------------------------

describe("Theme", () => {
  it("the inline script in index.html applies a saved theme before React loads", () => {
    const script = /<script>([\s\S]*?)<\/script>/.exec(indexHtml)![1];
    expect(script).toContain(THEME_STORAGE_KEY);

    localStorage.setItem(THEME_STORAGE_KEY, "dark");
    new Function(script)();
    expect(document.documentElement.getAttribute("data-theme")).toBe("dark");

    document.documentElement.removeAttribute("data-theme");
    localStorage.setItem(THEME_STORAGE_KEY, "nonsense");
    new Function(script)();
    expect(document.documentElement.hasAttribute("data-theme")).toBe(false);
  });

  it("saves an explicit choice and clears it for System", async () => {
    mockApi({ "GET /auth/me": STUDENT });
    renderAt("/profile");
    const group = await screen.findByRole("group", { name: "Theme" });
    expect(within(group).getByRole("radio", { name: "System" })).toBeChecked();

    await userEvent.click(within(group).getByRole("radio", { name: "Dark" }));
    expect(document.documentElement.getAttribute("data-theme")).toBe("dark");
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBe("dark");

    await userEvent.click(within(group).getByRole("radio", { name: "Light" }));
    expect(document.documentElement.getAttribute("data-theme")).toBe("light");

    await userEvent.click(within(group).getByRole("radio", { name: "System" }));
    expect(document.documentElement.hasAttribute("data-theme")).toBe(false);
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBeNull();
  });

  it("restores the saved choice after a reload", async () => {
    localStorage.setItem(THEME_STORAGE_KEY, "dark");
    mockApi({ "GET /auth/me": STUDENT });
    renderAt("/profile");
    expect(await screen.findByRole("radio", { name: "Dark" })).toBeChecked();
    expect(document.documentElement.getAttribute("data-theme")).toBe("dark");
  });

  it("follows the operating system while System is selected", async () => {
    mockApi({ "GET /auth/me": STUDENT });
    renderAt("/profile");
    expect(await screen.findByText("Following your device: currently light.")).toBeInTheDocument();
    act(() => setOsDark(true));
    expect(screen.getByText("Following your device: currently dark.")).toBeInTheDocument();
    expect(document.documentElement.hasAttribute("data-theme")).toBe(false); // CSS media query does the work
  });
});

// --- Announcements -------------------------------------------------------------------------

describe("Announcement feed", () => {
  it("shows announcements as plain text with audience and author", async () => {
    mockApi({ "GET /auth/me": STUDENT, "GET /announcements": list([ann({ body: "<b>Not bold</b>\nLine two" })]) });
    renderAt("/announcements");
    const card = await screen.findByRole("article", { name: "Lab moved to Lab 3" });
    expect(within(card).getByText("BTECH · CSE · Sem 3")).toBeInTheDocument();
    expect(within(card).getByText(/Farhan CSE Faculty/)).toBeInTheDocument();
    expect(card.querySelector("b")).toBeNull(); // HTML is shown as text, never rendered
    expect(within(card).getByText(/<b>Not bold<\/b>/)).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "New announcement" })).not.toBeInTheDocument();
    expect(screen.queryByRole("navigation", { name: "Announcement views" })).not.toBeInTheDocument();
  });

  it("labels everyone-announcements and expiry", async () => {
    mockApi({
      "GET /auth/me": STUDENT,
      "GET /announcements": list([ann({ program: null, branch: null, semester: null, expires_at: "2026-12-31T12:00:00Z" })]),
    });
    renderAt("/announcements");
    const card = await screen.findByRole("article");
    expect(within(card).getByText("Everyone")).toBeInTheDocument();
    expect(within(card).getByText(/Until/)).toBeInTheDocument();
  });

  it("has a friendly empty state", async () => {
    mockApi({ "GET /auth/me": STUDENT, "GET /announcements": list([]) });
    renderAt("/announcements");
    expect(await screen.findByText("No announcements right now")).toBeInTheDocument();
  });

  it("shows the latest announcements on the dashboard", async () => {
    mockApi({ "GET /auth/me": STUDENT, "GET /health": HEALTH, "GET /announcements": list([ann()]) });
    renderAt("/");
    const section = await screen.findByRole("region", { name: "Latest announcements" });
    expect(await within(section).findByText("Lab moved to Lab 3")).toBeInTheDocument();
  });
});

describe("Managing announcements", () => {
  it("lists drafts and scheduled items with their state for staff", async () => {
    const { calls } = mockApi({
      "GET /auth/me": FACULTY,
      "GET /announcements/manage": list([
        ann({ id: 2, title: "Hackathon draft", status: "draft", state: "draft", can_manage: true }),
        ann({ id: 3, title: "Results soon", state: "scheduled", can_manage: true }),
      ]),
    });
    renderAt("/announcements?view=manage");
    expect(await screen.findByText("Hackathon draft")).toBeInTheDocument();
    expect(screen.getByText("Draft", { selector: ".tag" })).toBeInTheDocument();
    expect(screen.getByText("Scheduled", { selector: ".tag" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Manage" })).toHaveAttribute("aria-current", "page");

    await userEvent.selectOptions(screen.getByLabelText("Show"), "draft");
    await waitFor(() => {
      const urls = (globalThis.fetch as unknown as { mock: { calls: [string][] } }).mock.calls.map((c) => String(c[0]));
      expect(urls.some((u) => u.includes("/announcements/manage?") && u.includes("state=draft"))).toBe(true);
    });
    expect(calls.length).toBeGreaterThan(0);
  });

  it("validates and posts a scoped announcement with an expiry", async () => {
    const { calls } = mockApi({
      "GET /auth/me": FACULTY,
      "GET /documents/options": OPTIONS,
      "POST /announcements": ({ body }) => json(ann({ ...JSON.parse(String(body)), id: 9, can_manage: true }), 201),
      "GET /announcements": list([]),
    });
    renderAt("/announcements/new");
    const program = await screen.findByLabelText("Program");
    expect(within(program).queryByRole("option", { name: /Everyone/ })).not.toBeInTheDocument(); // admins only

    await userEvent.click(screen.getByRole("button", { name: "Publish" }));
    expect(screen.getByText(/Enter a title/)).toBeInTheDocument();
    expect(screen.getByText(/Choose a branch you teach/)).toBeInTheDocument();

    await userEvent.type(screen.getByLabelText("Title"), "Lab moved");
    await userEvent.type(screen.getByLabelText("Message"), "Now in Lab 3.");
    await userEvent.selectOptions(screen.getByLabelText("Branch"), "1");
    await userEvent.click(screen.getByLabelText("Remove automatically after a date"));
    await userEvent.type(screen.getByLabelText("Remove at"), "2099-01-31T09:00");
    await userEvent.click(screen.getByRole("button", { name: "Publish" }));

    await waitFor(() => expect(calls.some((c) => c.method === "POST")).toBe(true));
    const sent = calls.find((c) => c.method === "POST")!.body as Record<string, unknown>;
    expect(sent).toMatchObject({ title: "Lab moved", body: "Now in Lab 3.", program_id: 1, branch_id: 1, semester_id: null, status: "published" });
    expect(new Date(sent.expires_at as string).toISOString()).toBe(new Date("2099-01-31T09:00").toISOString());
    expect(await screen.findByText("Announcement published.")).toBeInTheDocument();
  });

  it("rejects a schedule time in the past", async () => {
    mockApi({ "GET /auth/me": ADMIN, "GET /documents/options": OPTIONS });
    renderAt("/announcements/new");
    await userEvent.type(await screen.findByLabelText("Title"), "Old news");
    await userEvent.type(screen.getByLabelText("Message"), "Body");
    await userEvent.click(screen.getByLabelText("Schedule for later"));
    await userEvent.type(screen.getByLabelText("Go live at"), "2020-01-01T09:00");
    await userEvent.click(screen.getByRole("button", { name: "Schedule" }));
    expect(screen.getByText("Choose a time in the future.")).toBeInTheDocument();
  });

  it("admins can address everyone", async () => {
    mockApi({ "GET /auth/me": ADMIN, "GET /documents/options": OPTIONS });
    renderAt("/announcements/new");
    expect(await screen.findByRole("option", { name: "Everyone (all programs)" })).toBeInTheDocument();
  });

  it("archives from the edit page", async () => {
    const { calls } = mockApi({
      "GET /auth/me": FACULTY,
      "GET /documents/options": OPTIONS,
      "GET /announcements/5": ann({ id: 5, can_manage: true }),
      "PATCH /announcements/5": ann({ id: 5, can_manage: true, status: "archived", state: "archived" }),
      "GET /announcements/manage": list([]),
    });
    vi.spyOn(window, "confirm").mockReturnValue(true);
    renderAt("/announcements/5/edit");
    await userEvent.click(await screen.findByRole("button", { name: "Archive" }));
    await waitFor(() => expect(calls.find((c) => c.method === "PATCH")?.body).toEqual({ status: "archived" }));
    expect(await screen.findByText("Announcement archived.")).toBeInTheDocument();
  });

  it("blocks students from the announcement form", async () => {
    mockApi({ "GET /auth/me": STUDENT });
    renderAt("/announcements/new");
    expect(await screen.findByText("You don't have access to this page")).toBeInTheDocument();
  });
});

// --- Academic structure admin ----------------------------------------------------------------

describe("Academic structure administration", () => {
  it("lets admins deactivate a branch and shows server errors", async () => {
    const { calls } = mockApi({
      "GET /auth/me": ADMIN,
      "GET /academics/programs": PROGRAMS,
      "PATCH /admin/academics/branches/1": json({ ...PROGRAMS[0].branches[0], is_active: false }),
      "PATCH /admin/academics/programs/1": json({ detail: "Bachelor of Technology already has 2 branch(es)." }, 409),
    });
    renderAt("/academics");
    expect(await screen.findByRole("button", { name: "Add program" })).toBeInTheDocument();

    await userEvent.click(await screen.findByRole("button", { name: "Deactivate CSE" }));
    expect(await screen.findByText("CSE deactivated.")).toBeInTheDocument();
    expect(calls.find((c) => c.method === "PATCH")!.body).toEqual({ is_active: false });

    await userEvent.click(screen.getByRole("button", { name: /Edit settings for BTECH/ }));
    await userEvent.selectOptions(screen.getByLabelText("Branches", { selector: "#ps-mode-1" }), "none");
    await userEvent.click(screen.getByRole("button", { name: "Save" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("already has 2 branch(es)");
  });

  it("creates a program", async () => {
    const { calls } = mockApi({
      "GET /auth/me": ADMIN,
      "GET /academics/programs": PROGRAMS,
      "POST /admin/academics/programs": json({ ...PROGRAMS[1], id: 9, code: "BSC" }, 201),
    });
    renderAt("/academics");
    await userEvent.click(await screen.findByRole("button", { name: "Add program" }));
    await userEvent.type(screen.getByLabelText("Code"), "bsc");
    await userEvent.type(screen.getByLabelText("Name"), "Bachelor of Science");
    await userEvent.click(screen.getByRole("button", { name: "Create program" }));
    expect(await screen.findByText("Added BSC.")).toBeInTheDocument();
    expect(calls.find((c) => c.method === "POST")!.body).toEqual({ code: "bsc", name: "Bachelor of Science", branch_mode: "none", semesters: 6 });
  });

  it("faculty get a read-only view", async () => {
    mockApi({ "GET /auth/me": FACULTY, "GET /academics/programs": PROGRAMS });
    renderAt("/academics");
    await screen.findByRole("heading", { name: /Bachelor of Technology/ });
    expect(screen.queryByRole("button", { name: "Add program" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Deactivate/ })).not.toBeInTheDocument();
  });
});

describe("Deployment config", () => {
  it("CSP hash in the nginx example matches the inline theme script", async () => {
    const { createHash } = await import("node:crypto");
    const { readFileSync } = await import("node:fs");
    const { resolve } = await import("node:path");
    const script = /<script>([\s\S]*?)<\/script>/.exec(indexHtml)![1];
    const hash = `'sha256-${createHash("sha256").update(script, "utf8").digest("base64")}'`;
    const nginx = readFileSync(resolve(__dirname, "../../../docs/deploy/nginx.conf.example"), "utf8");
    expect(nginx).toContain(hash);
  });
});
