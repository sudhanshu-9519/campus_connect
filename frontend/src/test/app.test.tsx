import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import { API_UNAVAILABLE_MESSAGE } from "../api/client";
import { renderAt } from "./render";
import { ADMIN, FACULTY, HEALTH, json, mockApi, PROGRAMS, STUDENT, UNAUTHENTICATED } from "./mockApi";


const nav = () => screen.getByRole("navigation", { name: "Primary" });

describe("Signing in", () => {
  it("redirects signed-out users to the login page", async () => {
    mockApi({ "GET /auth/me": UNAUTHENTICATED });
    renderAt("/profile");
    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeInTheDocument();
  });

  it("validates the form before calling the API", async () => {
    const { calls } = mockApi({ "GET /auth/me": UNAUTHENTICATED });
    renderAt("/login");
    await userEvent.click(await screen.findByRole("button", { name: "Sign in" }));
    expect(screen.getByText("Enter your email address.")).toBeInTheDocument();
    expect(screen.getByText("Enter your password.")).toBeInTheDocument();
    expect(calls.some((c) => c.path === "/auth/login")).toBe(false);
  });

  it("shows the server's error for wrong credentials", async () => {
    mockApi({
      "GET /auth/me": UNAUTHENTICATED,
      "POST /auth/login": json({ detail: "Incorrect email or password." }, 401),
    });
    renderAt("/login");
    await userEvent.type(await screen.findByLabelText("Email"), "student.cse@campus.local");
    await userEvent.type(screen.getByLabelText("Password"), "wrong-pass1");
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Incorrect email or password.");
    expect(screen.getByRole("heading", { name: "Sign in" })).toBeInTheDocument();
  });

  it("signs in, sends the CSRF header, and returns to the requested page", async () => {
    const { calls } = mockApi({
      "GET /auth/me": UNAUTHENTICATED,
      "POST /auth/login": STUDENT,
      "GET /health": HEALTH,
    });
    renderAt("/profile");
    await userEvent.type(await screen.findByLabelText("Email"), "student.cse@campus.local");
    await userEvent.type(screen.getByLabelText("Password"), "Student@1234");
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByRole("heading", { name: "Profile & settings" })).toBeInTheDocument();
    const login = calls.find((c) => c.path === "/auth/login")!;
    expect(login.headers["X-Requested-With"]).toBe("campus-connection");
    expect(login.body).toEqual({ email: "student.cse@campus.local", password: "Student@1234" });
  });

  it("shows a helpful error when the API cannot be reached, and can retry", async () => {
    const { spy } = mockApi({});
    spy.mockRejectedValue(new TypeError("Failed to fetch"));
    renderAt("/");
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Server unavailable");
    expect(alert).toHaveTextContent(API_UNAVAILABLE_MESSAGE);

    spy.mockReset();
    mockApi({ "GET /auth/me": STUDENT, "GET /health": HEALTH });
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByRole("heading", { name: /Welcome, Sahil/ })).toBeInTheDocument();
  });

  it("signs out through the API and returns to the login page", async () => {
    const { calls } = mockApi({ "GET /auth/me": STUDENT, "GET /health": HEALTH, "POST /auth/logout": new Response(null, { status: 204 }) });
    renderAt("/");
    await userEvent.click(await screen.findByRole("button", { name: "Sign out" }));
    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeInTheDocument();
    expect(calls.some((c) => c.method === "POST" && c.path === "/auth/logout")).toBe(true);
  });

  it("returns to the login page when a session expires mid-use", async () => {
    let me = 0;
    mockApi({
      "GET /auth/me": () => (me++ === 0 ? json(ADMIN) : UNAUTHENTICATED()),
      "GET /health": HEALTH,
      "GET /academics/programs": UNAUTHENTICATED,
      "GET /admin/users": UNAUTHENTICATED,
    });
    renderAt("/admin/users");
    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeInTheDocument();
  });
});

describe("Role-aware navigation", () => {
  it("students don't see admin or faculty links and get a no-access page", async () => {
    mockApi({ "GET /auth/me": STUDENT, "GET /health": HEALTH });
    renderAt("/admin/users");
    expect(await screen.findByText("You don't have access to this page")).toBeInTheDocument();
    expect(within(nav()).queryByRole("link", { name: "Users" })).not.toBeInTheDocument();
    expect(within(nav()).queryByRole("link", { name: "Academic structure" })).not.toBeInTheDocument();
    expect(within(nav()).getByRole("link", { name: "Document library" })).toBeInTheDocument();
  });

  it("faculty see academic structure but not user management", async () => {
    mockApi({ "GET /auth/me": FACULTY, "GET /health": HEALTH });
    renderAt("/");
    await screen.findByRole("heading", { name: /Welcome, Farhan/ });
    expect(within(nav()).getByRole("link", { name: "Academic structure" })).toBeInTheDocument();
    expect(within(nav()).queryByRole("link", { name: "Users" })).not.toBeInTheDocument();
    expect(screen.getByText("BTECH · CSE · all semesters")).toBeInTheDocument();
  });

  it("admins see user management", async () => {
    mockApi({
      "GET /auth/me": ADMIN,
      "GET /academics/programs": PROGRAMS,
      "GET /admin/users": { items: [ADMIN, FACULTY, STUDENT], total: 3 },
    });
    renderAt("/admin/users");
    expect(await screen.findByRole("heading", { name: "Users" })).toBeInTheDocument();
    expect(within(nav()).getByRole("link", { name: "Users" })).toBeInTheDocument();
    expect(await screen.findByText("student.cse@campus.local")).toBeInTheDocument();
    expect(screen.getByText("BTECH · CSE · Sem 3")).toBeInTheDocument();
  });
});

describe("Profile", () => {
  it("shows the student's scope and only sends the name when saving", async () => {
    const { calls } = mockApi({
      "GET /auth/me": STUDENT,
      "PATCH /auth/me": ({ body }) => json({ ...STUDENT, full_name: JSON.parse(String(body)).full_name }),
    });
    renderAt("/profile");
    expect(await screen.findByText("Computer Science and Engineering (CSE)")).toBeInTheDocument();
    expect(screen.getByText(/Only an administrator can change your role/)).toBeInTheDocument();

    const name = screen.getByLabelText("Full name");
    await userEvent.clear(name);
    await userEvent.type(name, "Sahil Kumar");
    await userEvent.click(screen.getByRole("button", { name: "Save name" }));
    expect(await screen.findByText("Name updated.")).toBeInTheDocument();
    expect(calls.find((c) => c.method === "PATCH")!.body).toEqual({ full_name: "Sahil Kumar" });
  });

  it("checks that the new passwords match before submitting", async () => {
    const { calls } = mockApi({ "GET /auth/me": STUDENT });
    renderAt("/profile");
    await userEvent.type(await screen.findByLabelText("Current password"), "Student@1234");
    await userEvent.type(screen.getByLabelText("New password"), "Fresh@2026");
    await userEvent.type(screen.getByLabelText("Confirm new password"), "Fresh@2027");
    await userEvent.click(screen.getByRole("button", { name: "Change password" }));
    expect(await screen.findByText("The new passwords don't match.")).toBeInTheDocument();
    expect(calls.some((c) => c.path === "/auth/me/password")).toBe(false);
  });
});

describe("Admin user form", () => {
  function setup() {
    return mockApi({
      "GET /auth/me": ADMIN,
      "GET /academics/programs": PROGRAMS,
      "GET /admin/users": { items: [ADMIN], total: 1 },
      "POST /admin/users": ({ body }) => json({ ...STUDENT, ...JSON.parse(String(body)), id: 99 }, 201),
    });
  }

  it("requires a branch for B.Tech and hides it for BCA", async () => {
    const { calls } = setup();
    renderAt("/admin/users");
    await userEvent.click(await screen.findByRole("button", { name: "New user" }));
    await userEvent.type(screen.getByLabelText("Full name"), "New Person");
    await userEvent.type(screen.getByLabelText("Email"), "new.person@campus.local");
    await userEvent.type(screen.getByLabelText("Initial password"), "Valid@1234");

    await userEvent.selectOptions(screen.getByLabelText("Program"), "1");
    await userEvent.selectOptions(screen.getByLabelText("Semester"), "3");
    await userEvent.click(screen.getByRole("button", { name: "Create user" }));
    expect(screen.getByText("Choose a branch.")).toBeInTheDocument();
    expect(calls.some((c) => c.method === "POST")).toBe(false);

    await userEvent.selectOptions(screen.getByLabelText("Program"), "2");
    expect(screen.queryByLabelText(/Branch/)).not.toBeInTheDocument();
    await userEvent.selectOptions(screen.getByLabelText("Semester"), "20");
    await userEvent.click(screen.getByRole("button", { name: "Create user" }));

    await waitFor(() => expect(calls.some((c) => c.method === "POST")).toBe(true));
    expect(calls.find((c) => c.method === "POST")!.body).toMatchObject({
      role: "student",
      program_id: 2,
      branch_id: null,
      semester_id: 20,
      assignments: [],
    });
    expect(await screen.findByText(/Created/)).toBeInTheDocument();
  });

  it("does not let admins change their own role", async () => {
    setup();
    renderAt("/admin/users");
    await userEvent.click(await screen.findByRole("button", { name: "Edit Asha Admin" }));
    expect(screen.getByLabelText("Role")).toBeDisabled();
    expect(screen.getByLabelText("Account is active")).toBeDisabled();
  });
});

describe("App shell", () => {
  it("toggles the mobile menu with an accessible button", async () => {
    mockApi({ "GET /auth/me": STUDENT, "GET /health": HEALTH });
    renderAt("/");
    const toggle = await screen.findByRole("button", { name: "Open menu" });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    await userEvent.click(toggle);
    expect(screen.getByRole("button", { name: "Close menu" })).toHaveAttribute("aria-expanded", "true");
  });

  it("shows a not-found page inside the shell", async () => {
    mockApi({ "GET /auth/me": STUDENT });
    renderAt("/does-not-exist");
    expect(await screen.findByRole("heading", { name: "Page not found" })).toBeInTheDocument();
  });

  it("treats a proxy 5xx with a non-JSON body as the API being unavailable", async () => {
    mockApi({ "GET /auth/me": new Response("proxy error", { status: 502 }) });
    renderAt("/");
    expect(await screen.findByRole("alert")).toHaveTextContent(API_UNAVAILABLE_MESSAGE);
  });
});

describe("Academic structure page", () => {
  it("shows faculty a read-only list with BCA without branches", async () => {
    mockApi({ "GET /auth/me": FACULTY, "GET /academics/programs": PROGRAMS });
    renderAt("/academics");
    expect(await screen.findByRole("heading", { name: /Bachelor of Technology/ })).toBeInTheDocument();
    expect(screen.getByText(/CSE · Computer Science/)).toBeInTheDocument();
    expect(screen.getByText(/No branches/)).toBeInTheDocument();
  });
});

afterEach(() => vi.restoreAllMocks());
