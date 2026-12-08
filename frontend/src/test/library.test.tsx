import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import * as client from "../api/client";
import type { DocumentItem, DocumentOptions } from "../api/types";
import { renderAt } from "./render";
import { ADMIN, FACULTY, json, mockApi, STUDENT } from "./mockApi";

vi.mock("../api/client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api/client")>();
  return { ...actual, apiUpload: vi.fn() };
});


const BTECH = { id: 1, code: "BTECH", name: "Bachelor of Technology", branch_label: "Branch" };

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
  subjects: [{ id: 5, code: "CS301", name: "Data Structures", program_id: 1, branch_id: 1, semester_id: 3 }],
  categories: [
    { value: "pyq", label: "Previous year papers" },
    { value: "notes", label: "Notes" },
  ],
  file_types: [{ value: "pdf", label: "PDF" }],
  academic_years: ["2025-26", "2024-25"],
  upload: { max_bytes: 1024 * 1024, extensions: ["pdf", "docx", "txt"] },
};

function makeDoc(overrides: Partial<DocumentItem> = {}): DocumentItem {
  return {
    id: 7,
    title: "Data Structures – 2024 question paper",
    description: "End-semester paper",
    category: "pyq",
    academic_year: "2024-25",
    original_filename: "ds-2024.pdf",
    file_ext: "pdf",
    mime_type: "application/pdf",
    size_bytes: 2048,
    program: BTECH,
    branch: { id: 1, code: "CSE", name: "Computer Science and Engineering" },
    semester: { id: 3, number: 3 },
    subject: { id: 5, code: "CS301", name: "Data Structures" },
    status: "published",
    uploaded_by: { id: 20, full_name: "Farhan CSE Faculty" },
    updated_by: null,
    archived_by: null,
    archived_at: null,
    created_at: "2026-01-10T10:00:00Z",
    updated_at: "2026-01-10T10:00:00Z",
    can_manage: false,
    download_url: "/api/documents/7/download",
    ...overrides,
  };
}

const list = (items: DocumentItem[]) => ({ items, total: items.length, limit: 20, offset: 0 });

describe("Library for students", () => {
  it("lists documents with metadata and a download link, without staff controls", async () => {
    mockApi({ "GET /auth/me": STUDENT, "GET /documents/options": OPTIONS, "GET /documents": list([makeDoc()]) });
    renderAt("/library");
    const link = await screen.findByRole("link", { name: "Data Structures – 2024 question paper" });
    expect(link).toHaveAttribute("href", "/library/7");
    expect(screen.getByRole("link", { name: /Download Data Structures/ })).toHaveAttribute("href", "/api/documents/7/download");
    expect(screen.getByText(/BTECH · CSE · Sem 3 · CS301 Data Structures · 2024-25/)).toBeInTheDocument();
    expect(screen.getByText(/Farhan CSE Faculty/)).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Upload document" })).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Show")).not.toBeInTheDocument(); // archived toggle is staff-only
  });

  it("sends filters and the debounced search to the API", async () => {
    mockApi({ "GET /auth/me": STUDENT, "GET /documents/options": OPTIONS, "GET /documents": list([]) });
    renderAt("/library");
    await screen.findByText("No documents yet");

    await userEvent.selectOptions(screen.getByLabelText("Category"), "pyq");
    await userEvent.selectOptions(screen.getByLabelText("Sort by"), "oldest");
    await userEvent.type(screen.getByLabelText("Search"), "linked");

    await waitFor(() => {
      const urls = (globalThis.fetch as unknown as { mock: { calls: [string][] } }).mock.calls.map((c) => String(c[0]));
      const last = urls.filter((u) => u.startsWith("/api/documents?")).at(-1)!;
      const q = new URLSearchParams(last.split("?")[1]);
      expect(q.get("category")).toBe("pyq");
      expect(q.get("sort")).toBe("oldest");
      expect(q.get("q")).toBe("linked");
    });
    expect(await screen.findByText("No documents match your search")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Clear filters/ })).toBeInTheDocument();
  });

  it("explains when the document can't be found", async () => {
    mockApi({ "GET /auth/me": STUDENT, "GET /documents/99": json({ detail: "Document not found." }, 404) });
    renderAt("/library/99");
    expect(await screen.findByText("Document not found")).toBeInTheDocument();
  });

  it("does not offer manage actions on the detail page", async () => {
    mockApi({ "GET /auth/me": STUDENT, "GET /documents/7": makeDoc() });
    renderAt("/library/7");
    expect(await screen.findByRole("heading", { name: makeDoc().title })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Download PDF/ })).toHaveAttribute("href", "/api/documents/7/download");
    expect(screen.queryByRole("button", { name: "Archive" })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Edit details" })).not.toBeInTheDocument();
  });

  it("blocks the upload page for students", async () => {
    mockApi({ "GET /auth/me": STUDENT });
    renderAt("/library/upload");
    expect(await screen.findByText("You don't have access to this page")).toBeInTheDocument();
  });
});

describe("Managing documents", () => {
  it("lets staff archive a document they manage", async () => {
    const { calls } = mockApi({
      "GET /auth/me": FACULTY,
      "GET /documents/7": makeDoc({ can_manage: true }),
      "POST /documents/7/archive": makeDoc({ can_manage: true, status: "archived", archived_at: "2026-02-01T00:00:00Z", archived_by: { id: 20, full_name: "Farhan CSE Faculty" } }),
    });
    vi.spyOn(window, "confirm").mockReturnValue(true);
    renderAt("/library/7");
    await userEvent.click(await screen.findByRole("button", { name: "Archive" }));
    expect(await screen.findByText("Document archived.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Restore" })).toBeInTheDocument();
    expect(calls.some((c) => c.method === "POST" && c.path === "/documents/7/archive")).toBe(true);
  });

  it("shows permanent delete only to admins on archived documents", async () => {
    mockApi({ "GET /auth/me": ADMIN, "GET /documents/7": makeDoc({ can_manage: true, status: "archived" }) });
    renderAt("/library/7");
    expect(await screen.findByRole("button", { name: "Delete permanently" })).toBeInTheDocument();
  });
});

describe("Upload form", () => {
  function setup() {
    return mockApi({ "GET /auth/me": FACULTY, "GET /documents/options": OPTIONS, "GET /documents/42": makeDoc({ id: 42, can_manage: true }) });
  }

  async function fillBasics() {
    await userEvent.type(await screen.findByLabelText("Title"), "Linked list notes");
    await userEvent.selectOptions(screen.getByLabelText("Category"), "notes");
  }

  it("requires a branch when the faculty member can't target all branches", async () => {
    setup();
    renderAt("/library/upload");
    await fillBasics();
    const branch = screen.getByLabelText("Branch");
    expect(within(branch).queryByRole("option", { name: /All branches/ })).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Upload" }));
    expect(screen.getByText(/Choose a branch/)).toBeInTheDocument();
    expect(screen.getByText("Choose a file to upload.")).toBeInTheDocument();
    expect(client.apiUpload).not.toHaveBeenCalled();
  });

  it("rejects disallowed and oversized files before uploading", async () => {
    setup();
    renderAt("/library/upload");
    await fillBasics();
    await userEvent.selectOptions(screen.getByLabelText("Branch"), "1");
    const input = screen.getByLabelText("File");

    await userEvent.upload(input, new File(["MZ"], "setup.exe", { type: "application/octet-stream" }), { applyAccept: false });
    await userEvent.click(screen.getByRole("button", { name: "Upload" }));
    expect(screen.getByText(/This file type isn't allowed/)).toBeInTheDocument();

    await userEvent.upload(input, new File([new Uint8Array(2 * 1024 * 1024)], "big.pdf", { type: "application/pdf" }));
    await userEvent.click(screen.getByRole("button", { name: "Upload" }));
    expect(screen.getByText(/the limit is 1 MB/)).toBeInTheDocument();
    expect(client.apiUpload).not.toHaveBeenCalled();
  });

  it("uploads with the chosen scope and opens the new document", async () => {
    setup();
    vi.mocked(client.apiUpload).mockImplementation(async (_path, _form, onProgress) => {
      onProgress?.(0.5);
      return makeDoc({ id: 42, can_manage: true, title: "Linked list notes" });
    });
    renderAt("/library/upload");
    await fillBasics();
    await userEvent.selectOptions(screen.getByLabelText("Branch"), "1");
    await userEvent.selectOptions(screen.getByLabelText("Semester"), "3");
    await userEvent.selectOptions(screen.getByLabelText(/Subject/), "5");
    await userEvent.upload(screen.getByLabelText("File"), new File(["%PDF-1.4"], "notes.pdf", { type: "application/pdf" }));
    await userEvent.click(screen.getByRole("button", { name: "Upload" }));

    expect(await screen.findByText("Document uploaded.")).toBeInTheDocument();
    const [path, form] = vi.mocked(client.apiUpload).mock.calls[0];
    expect(path).toBe("/documents");
    expect(Object.fromEntries([...(form as FormData).entries()].filter(([k]) => k !== "file"))).toEqual({
      title: "Linked list notes",
      category: "notes",
      academic_year: expect.stringMatching(/^\d{4}-\d{2}$/),
      program_id: "1",
      branch_id: "1",
      semester_id: "3",
      subject_id: "5",
    });
    expect(((form as FormData).get("file") as File).name).toBe("notes.pdf");
  });

  it("shows the server's error message", async () => {
    setup();
    vi.mocked(client.apiUpload).mockRejectedValue(new client.ApiError("The file's contents don't look like a PDF (.pdf) file.", 422));
    renderAt("/library/upload");
    await fillBasics();
    await userEvent.selectOptions(screen.getByLabelText("Branch"), "1");
    await userEvent.upload(screen.getByLabelText("File"), new File(["nope"], "fake.pdf", { type: "application/pdf" }));
    await userEvent.click(screen.getByRole("button", { name: "Upload" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("don't look like a PDF");
  });

  it("edits metadata without a file field", async () => {
    const { calls } = mockApi({
      "GET /auth/me": FACULTY,
      "GET /documents/options": OPTIONS,
      "GET /documents/42": makeDoc({ id: 42, can_manage: true }),
      "PATCH /documents/42": ({ body }) => json(makeDoc({ id: 42, can_manage: true, ...JSON.parse(String(body)) })),
    });
    renderAt("/library/42/edit");
    const title = await screen.findByLabelText("Title");
    expect(screen.queryByLabelText("File")).not.toBeInTheDocument();
    await userEvent.clear(title);
    await userEvent.type(title, "Renamed paper");
    await userEvent.click(screen.getByRole("button", { name: "Save changes" }));
    await waitFor(() => expect(calls.some((c) => c.method === "PATCH")).toBe(true));
    expect(calls.find((c) => c.method === "PATCH")!.body).toMatchObject({ title: "Renamed paper", program_id: 1, branch_id: 1, semester_id: 3, subject_id: 5 });
  });
});

afterEach(() => {
  vi.mocked(client.apiUpload).mockReset();
});
