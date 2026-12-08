import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { DirectoryProfile, FacultyCard } from "../api/types";
import { ADMIN, FACULTY, json, mockApi, PROGRAMS, STUDENT } from "./mockApi";
import { renderAt } from "./render";

const BTECH = { id: 1, code: "BTECH", name: "Bachelor of Technology", branch_label: "Branch" };

const CSE_TEACHER: FacultyCard = {
  id: 20,
  full_name: "Farhan CSE Faculty",
  email: "faculty.cse@campus.local",
  designation: "Associate Professor",
  department: "Department of Computer Science and Engineering",
  office_location: "Block A, Room 214",
  office_hours: "Mon & Wed, 2:00–4:00 pm",
  bio: "Teaches data structures.",
  phone: "+91 98765 43210",
  teaches: [{ program: BTECH, branch: { id: 1, code: "CSE", name: "Computer Science and Engineering" }, semester: null }],
};

const MBA_TEACHER: FacultyCard = {
  id: 21,
  full_name: "Meera MBA Faculty",
  email: "faculty.mba@campus.local",
  designation: "Professor",
  department: "School of Management",
  office_location: null,
  office_hours: null,
  bio: null,
  phone: null, // has a private number on the server; never sent
  teaches: [],
};

const list = (items: FacultyCard[]) => ({ items, total: items.length, limit: 100, offset: 0 });

const MY_PROFILE: DirectoryProfile = {
  user_id: 20,
  full_name: "Farhan CSE Faculty",
  email: "faculty.cse@campus.local",
  designation: "Associate Professor",
  department: "Department of Computer Science and Engineering",
  office_location: "Block A, Room 214",
  office_hours: "Mon & Wed, 2:00–4:00 pm",
  bio: null,
  phone: null,
  show_phone: false,
};

function directoryRoutes(user: unknown, extra: Record<string, unknown> = {}) {
  return mockApi({
    "GET /auth/me": user as object,
    "GET /academics/programs": PROGRAMS,
    "GET /directory/departments": ["Department of Computer Science and Engineering", "School of Management"],
    "GET /directory/faculty": list([CSE_TEACHER, MBA_TEACHER]),
    ...(extra as Record<string, object>),
  });
}

describe("Faculty directory", () => {
  it("shows contact details, teaching and only shared phone numbers", async () => {
    directoryRoutes(STUDENT);
    renderAt("/directory");
    const cse = await screen.findByRole("article", { name: "Farhan CSE Faculty" });
    expect(within(cse).getByText("Associate Professor")).toBeInTheDocument();
    expect(within(cse).getByText("BTECH · CSE · all semesters")).toBeInTheDocument();
    expect(within(cse).getByRole("link", { name: "faculty.cse@campus.local" })).toHaveAttribute("href", "mailto:faculty.cse@campus.local");
    expect(within(cse).getByRole("link", { name: "+91 98765 43210" })).toHaveAttribute("href", "tel:+919876543210");

    const mba = screen.getByRole("article", { name: "Meera MBA Faculty" });
    expect(within(mba).queryByRole("link", { name: /^\+?\d/ })).not.toBeInTheDocument();
    expect(screen.getByText("2 faculty members")).toBeInTheDocument();
  });

  it("gives students no edit controls", async () => {
    directoryRoutes(STUDENT);
    renderAt("/directory");
    await screen.findByRole("article", { name: "Farhan CSE Faculty" });
    expect(screen.queryByRole("link", { name: /Edit my profile/ })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /Edit directory profile/ })).not.toBeInTheDocument();
  });

  it("lets faculty edit only their own card", async () => {
    directoryRoutes(FACULTY);
    renderAt("/directory");
    await screen.findByRole("article", { name: "Farhan CSE Faculty" });
    expect(screen.getByRole("link", { name: /Edit my profile/ })).toHaveAttribute("href", "/directory/me/edit");
    expect(screen.getByRole("link", { name: "Edit directory profile for Farhan CSE Faculty" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Edit directory profile for Meera MBA Faculty" })).not.toBeInTheDocument();
  });

  it("sends search and filters to the API", async () => {
    directoryRoutes(STUDENT);
    renderAt("/directory");
    await screen.findByRole("article", { name: "Farhan CSE Faculty" });
    await userEvent.selectOptions(screen.getByLabelText("Teaches in"), "1");
    await userEvent.selectOptions(screen.getByLabelText("Branch"), "1");
    await userEvent.selectOptions(screen.getByLabelText("Department"), "School of Management");
    await userEvent.type(screen.getByLabelText("Search"), "meera");
    await waitFor(() => {
      const urls = (globalThis.fetch as unknown as { mock: { calls: [string][] } }).mock.calls.map((c) => String(c[0]));
      const last = new URLSearchParams(urls.filter((u) => u.startsWith("/api/directory/faculty?")).at(-1)!.split("?")[1]);
      expect(Object.fromEntries(last)).toMatchObject({ program_id: "1", branch_id: "1", department: "School of Management", q: "meera" });
    });
  });

  it("has a friendly empty state", async () => {
    directoryRoutes(STUDENT, { "GET /directory/faculty": list([]) });
    renderAt("/directory");
    expect(await screen.findByText("No faculty listed yet")).toBeInTheDocument();
  });

  it("shows a faculty member's full profile", async () => {
    mockApi({ "GET /auth/me": STUDENT, "GET /directory/faculty/21": MBA_TEACHER });
    renderAt("/directory/21");
    expect(await screen.findByRole("heading", { name: "Meera MBA Faculty" })).toBeInTheDocument();
    expect(screen.getByText("Office hours not listed")).toBeInTheDocument();
    expect(screen.getByText("No teaching assignments listed.")).toBeInTheDocument();
  });
});

describe("Directory profile form", () => {
  it("requires a number before sharing it, then saves to /directory/me", async () => {
    const { calls } = mockApi({
      "GET /auth/me": FACULTY,
      "GET /directory/me": MY_PROFILE,
      "PUT /directory/me": ({ body }) => json({ ...MY_PROFILE, ...JSON.parse(String(body)) }),
      "GET /directory/faculty/20": CSE_TEACHER,
    });
    renderAt("/directory/me/edit");
    await userEvent.click(await screen.findByLabelText("Show my phone number in the directory"));
    await userEvent.click(screen.getByRole("button", { name: "Save profile" }));
    expect(screen.getByText("Add a phone number before choosing to share it.")).toBeInTheDocument();
    expect(calls.some((c) => c.method === "PUT")).toBe(false);

    await userEvent.type(screen.getByLabelText(/Phone number/), "+91 98765 43210");
    await userEvent.clear(screen.getByLabelText("Office hours"));
    await userEvent.type(screen.getByLabelText("Office hours"), "Fri 10–12");
    await userEvent.click(screen.getByRole("button", { name: "Save profile" }));

    expect(await screen.findByText("Directory profile saved.")).toBeInTheDocument();
    expect(calls.find((c) => c.method === "PUT")!.body).toMatchObject({ phone: "+91 98765 43210", show_phone: true, office_hours: "Fri 10–12" });
  });

  it("uses the admin endpoint when an admin edits someone else", async () => {
    const { calls } = mockApi({
      "GET /auth/me": ADMIN,
      "GET /admin/directory/21": { ...MY_PROFILE, user_id: 21, full_name: "Meera MBA Faculty" },
      "PUT /admin/directory/21": { ...MY_PROFILE, user_id: 21 },
      "GET /directory/faculty/21": MBA_TEACHER,
    });
    renderAt("/directory/21/edit");
    expect(await screen.findByRole("heading", { name: "Edit Meera MBA Faculty" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Save profile" }));
    await waitFor(() => expect(calls.some((c) => c.method === "PUT" && c.path === "/admin/directory/21")).toBe(true));
  });

  it("refuses students", async () => {
    mockApi({ "GET /auth/me": STUDENT });
    renderAt("/directory/20/edit");
    expect(await screen.findByText("You can't edit this profile")).toBeInTheDocument();
  });
});
