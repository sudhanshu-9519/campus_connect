import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import { ErrorBoundary } from "../components/ErrorBoundary";
import type { Announcement } from "../api/types";
import { ADMIN, json, mockApi } from "./mockApi";
import { renderAt } from "./render";

describe("Error boundary", () => {
  it("shows a recovery message instead of a blank page", async () => {
    vi.spyOn(console, "error").mockImplementation(() => {});
    let broken = true;
    function Page() {
      if (broken) throw new Error("render bug");
      return <p>Recovered</p>;
    }
    render(
      <ErrorBoundary>
        <Page />
      </ErrorBoundary>,
    );
    expect(screen.getByRole("alert")).toHaveTextContent("Something went wrong on this page.");
    broken = false;
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(screen.getByText("Recovered")).toBeInTheDocument();
  });
});

describe("Server errors", () => {
  it("shows the server's JSON message for 500s rather than 'server unavailable'", async () => {
    mockApi({ "GET /auth/me": ADMIN, "GET /academics/programs": json({ detail: "Something went wrong on the server. Please try again." }, 500) });
    renderAt("/academics");
    expect(await screen.findByRole("alert")).toHaveTextContent("Something went wrong on the server");
  });
});

describe("Archived announcements", () => {
  it("lets admins delete them permanently", async () => {
    const archived: Announcement = {
      id: 4, title: "Old notice", body: "x", program: null, branch: null, semester: null, status: "archived", state: "archived",
      publish_at: null, expires_at: null, author: { id: 1, full_name: "Asha Admin" }, updated_by: null,
      created_at: "2026-01-01T00:00:00Z", updated_at: "2026-01-01T00:00:00Z", can_manage: true,
    };
    const { calls } = mockApi({
      "GET /auth/me": ADMIN,
      "GET /documents/options": { programs: [], subjects: [], categories: [], file_types: [], academic_years: [], upload: { max_bytes: 1, extensions: [] } },
      "GET /announcements/4": archived,
      "DELETE /announcements/4": new Response(null, { status: 204 }),
      "GET /announcements/manage": { items: [], total: 0, limit: 100, offset: 0 },
    });
    vi.spyOn(window, "confirm").mockReturnValue(true);
    renderAt("/announcements/4/edit");
    await userEvent.click(await screen.findByRole("button", { name: "Delete permanently" }));
    expect(await screen.findByText("Announcement deleted.")).toBeInTheDocument();
    expect(calls.some((c) => c.method === "DELETE" && c.path === "/announcements/4")).toBe(true);
  });
});
