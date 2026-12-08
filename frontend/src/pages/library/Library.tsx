import {
  CircleCheck,
  Clock,
  Download,
  GraduationCap,
  Library as LibraryIcon,
  Search,
  SlidersHorizontal,
  Upload,
  UserRound,
} from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useLocation, useSearchParams } from "react-router-dom";
import type { DocumentList, DocumentOptions } from "../../api/types";
import { useApi } from "../../api/useApi";
import { useAuth } from "../../auth/AuthContext";
import { StatusMessage } from "../../components/StatusMessage";
import { CategoryTag, FileIcon, PageHeader } from "../../components/ui";
import { formatAudience, formatBytes, formatDate } from "./format";

const PAGE_SIZE = 20;
const FILTER_KEYS = ["category", "program_id", "branch_id", "semester_id", "subject_id", "academic_year", "file_type"] as const;

export function Library() {
  const { user } = useAuth();
  const location = useLocation();
  const flash = (location.state as { message?: string } | null)?.message;
  const isStaff = user?.role === "admin" || user?.role === "faculty";

  const [params, setParams] = useSearchParams();
  const get = (k: string) => params.get(k) ?? "";
  const page = Math.max(1, Number(params.get("page") ?? "1") || 1);

  // Search box updates the URL after a short pause so we don't query on every keystroke.
  const [search, setSearch] = useState(get("q"));
  const [showFilters, setShowFilters] = useState(false);
  useEffect(() => {
    const t = setTimeout(() => {
      if (search.trim() !== get("q")) update({ q: search.trim() });
    }, 300);
    return () => clearTimeout(t);
  }, [search]); // only the typed text should trigger this

  function update(changes: Record<string, string>, resetPage = true) {
    const next = new URLSearchParams(params);
    for (const [k, v] of Object.entries(changes)) {
      if (v) next.set(k, v);
      else next.delete(k);
    }
    if (resetPage) next.delete("page");
    setParams(next, { replace: true });
  }

  const options = useApi<DocumentOptions>("/documents/options");
  const query = new URLSearchParams();
  for (const k of ["q", "status", "sort", ...FILTER_KEYS]) if (get(k)) query.set(k, get(k));
  query.set("limit", String(PAGE_SIZE));
  query.set("offset", String((page - 1) * PAGE_SIZE));
  const docs = useApi<DocumentList>(`/documents?${query}`);

  const opts = options.data;
  const program = opts?.programs.find((p) => String(p.id) === get("program_id")) ?? (opts?.programs.length === 1 ? opts.programs[0] : null);
  const subjects = (opts?.subjects ?? []).filter(
    (s) =>
      (!program || s.program_id === program.id) &&
      (!get("branch_id") || s.branch_id === null || String(s.branch_id) === get("branch_id")) &&
      (!get("semester_id") || String(s.semester_id) === get("semester_id")),
  );
  const activeFilters = FILTER_KEYS.filter((k) => get(k)).length + (get("q") ? 1 : 0);
  const archived = get("status") === "archived";

  return (
    <>
      <PageHeader
        icon={LibraryIcon}
        title="Document library"
        description={isStaff ? "Academic files for the programs you look after." : "Academic files for your program, branch and semester."}
        actions={
          isStaff && (
            <Link to="/library/upload" className="btn btn--primary">
              <Upload size={17} aria-hidden="true" />
              Upload document
            </Link>
          )
        }
      />

      {flash && (
        <p className="form-success" role="status">
          <CircleCheck size={18} aria-hidden="true" />
          {flash}
        </p>
      )}

      <form className="filters filters--library" role="search" aria-label="Search documents" onSubmit={(e) => e.preventDefault()}>
        <div className="field field--grow">
          <label htmlFor="doc-search">Search</label>
          <div className="input-icon">
            <Search size={17} aria-hidden="true" />
            <input id="doc-search" type="search" placeholder="Title, subject, file name…" value={search} onChange={(e) => setSearch(e.target.value)} />
          </div>
        </div>

        {/* On phones the filters fold away behind this button so results stay visible; on wider screens it's hidden. */}
        <button
          type="button"
          className="btn btn--secondary filters__toggle"
          aria-expanded={showFilters}
          aria-controls="library-filters"
          onClick={() => setShowFilters((v) => !v)}
        >
          <SlidersHorizontal size={17} aria-hidden="true" />
          Filters &amp; sort{activeFilters - (get("q") ? 1 : 0) > 0 ? ` (${activeFilters - (get("q") ? 1 : 0)})` : ""}
        </button>

        <div id="library-filters" className="filters__extra" data-open={showFilters}>
        <div className="field">
          <label htmlFor="f-category">Category</label>
          <select id="f-category" value={get("category")} onChange={(e) => update({ category: e.target.value })}>
            <option value="">All categories</option>
            {opts?.categories.map((c) => (
              <option key={c.value} value={c.value}>
                {c.label}
              </option>
            ))}
          </select>
        </div>

        {opts && opts.programs.length > 1 && (
          <div className="field">
            <label htmlFor="f-program">Program</label>
            <select
              id="f-program"
              value={get("program_id")}
              onChange={(e) => update({ program_id: e.target.value, branch_id: "", semester_id: "", subject_id: "" })}
            >
              <option value="">All programs</option>
              {opts.programs.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.code}
                </option>
              ))}
            </select>
          </div>
        )}

        {program && program.branch_mode !== "none" && program.branches.length > 0 && (
          <div className="field">
            <label htmlFor="f-branch">{program.branch_label ?? "Branch"}</label>
            <select id="f-branch" value={get("branch_id")} onChange={(e) => update({ branch_id: e.target.value, subject_id: "" })}>
              <option value="">Any</option>
              {program.branches.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.code}
                </option>
              ))}
            </select>
          </div>
        )}

        {program && program.semesters.length > 0 && (
          <div className="field">
            <label htmlFor="f-semester">Semester</label>
            <select id="f-semester" value={get("semester_id")} onChange={(e) => update({ semester_id: e.target.value, subject_id: "" })}>
              <option value="">Any</option>
              {program.semesters.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.number}
                </option>
              ))}
            </select>
          </div>
        )}

        {subjects.length > 0 && (
          <div className="field">
            <label htmlFor="f-subject">Subject</label>
            <select id="f-subject" value={get("subject_id")} onChange={(e) => update({ subject_id: e.target.value })}>
              <option value="">All subjects</option>
              {subjects.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.code} – {s.name}
                </option>
              ))}
            </select>
          </div>
        )}

        <div className="field">
          <label htmlFor="f-year">Academic year</label>
          <select id="f-year" value={get("academic_year")} onChange={(e) => update({ academic_year: e.target.value })}>
            <option value="">Any year</option>
            {opts?.academic_years.map((y) => (
              <option key={y} value={y}>
                {y}
              </option>
            ))}
          </select>
        </div>

        <div className="field">
          <label htmlFor="f-type">File type</label>
          <select id="f-type" value={get("file_type")} onChange={(e) => update({ file_type: e.target.value })}>
            <option value="">Any type</option>
            {opts?.file_types.map((t) => (
              <option key={t.value} value={t.value}>
                {t.label}
              </option>
            ))}
          </select>
        </div>

        <div className="field">
          <label htmlFor="f-sort">Sort by</label>
          <select id="f-sort" value={get("sort") || "newest"} onChange={(e) => update({ sort: e.target.value === "newest" ? "" : e.target.value })}>
            <option value="newest">Newest first</option>
            <option value="oldest">Oldest first</option>
            <option value="title">Title (A–Z)</option>
          </select>
        </div>

        {isStaff && (
          <div className="field">
            <label htmlFor="f-status">Show</label>
            <select id="f-status" value={get("status")} onChange={(e) => update({ status: e.target.value })}>
              <option value="">Published</option>
              <option value="archived">Archived</option>
            </select>
          </div>
        )}

        {activeFilters > 0 && (
          <div className="field field--end">
            <button
              type="button"
              className="btn btn--secondary"
              onClick={() => {
                setSearch("");
                setParams(new URLSearchParams(get("status") ? { status: get("status") } : {}), { replace: true });
              }}
            >
              Clear filters ({activeFilters})
            </button>
          </div>
        )}
        </div>
      </form>

      {options.error && (
        <StatusMessage kind="error" title="Couldn't load filters" onRetry={options.reload}>
          {options.error.message}
        </StatusMessage>
      )}

      <section aria-labelledby="results-heading" aria-busy={docs.loading}>
        <h2 id="results-heading" className="visually-hidden">
          Results
        </h2>
        {docs.loading && !docs.data && <StatusMessage kind="loading" title="Loading documents…" />}
        {docs.error && (
          <StatusMessage kind="error" title="Couldn't load documents" onRetry={docs.reload}>
            {docs.error.message}
          </StatusMessage>
        )}
        {docs.data && docs.data.total === 0 && (
          <StatusMessage kind="empty" title={activeFilters ? "No documents match your search" : archived ? "No archived documents" : "No documents yet"}>
            {activeFilters
              ? "Try removing a filter or searching for something else."
              : isStaff
                ? "Upload the first document for your students."
                : "Documents shared with your program will appear here."}
          </StatusMessage>
        )}

        {docs.data && docs.data.total > 0 && (
          <>
            <p className="result-count" aria-live="polite">
              Showing {docs.data.offset + 1}–{docs.data.offset + docs.data.items.length} of {docs.data.total}
              {docs.loading && " · updating…"}
            </p>
            <ul className="doc-list">
              {docs.data.items.map((d) => (
                <li key={d.id} className="doc-card card">
                  <FileIcon ext={d.file_ext} />
                  <div className="doc-card__main">
                    <div className="doc-card__tags">
                      <CategoryTag category={d.category} />
                      {d.status === "archived" && <span className="tag tag--archived">Archived</span>}
                    </div>
                    <h3 className="doc-card__title">
                      <Link to={`/library/${d.id}`}>{d.title}</Link>
                    </h3>
                    <p className="doc-card__meta">
                      <span>
                        <GraduationCap size={14} aria-hidden="true" />
                        {formatAudience(d)}
                        {d.subject && ` · ${d.subject.code} ${d.subject.name}`} · {d.academic_year}
                      </span>
                    </p>
                    <p className="doc-card__meta">
                      <span>
                        <UserRound size={14} aria-hidden="true" />
                        {d.uploaded_by.full_name}
                      </span>
                      <span>
                        <Clock size={14} aria-hidden="true" />
                        {formatDate(d.created_at)}
                      </span>
                      <span>
                        {d.file_ext.toUpperCase()} · {formatBytes(d.size_bytes)}
                      </span>
                    </p>
                  </div>
                  <a className="btn btn--secondary btn--small" href={d.download_url} download aria-label={`Download ${d.title}`}>
                    <Download size={16} aria-hidden="true" />
                    Download
                  </a>
                </li>
              ))}
            </ul>
            {docs.data.total > PAGE_SIZE && (
              <nav className="pager" aria-label="Pages">
                <button type="button" className="btn btn--secondary" disabled={page <= 1} onClick={() => update({ page: String(page - 1) }, false)}>
                  Previous
                </button>
                <span>
                  Page {page} of {Math.ceil(docs.data.total / PAGE_SIZE)}
                </span>
                <button
                  type="button"
                  className="btn btn--secondary"
                  disabled={page * PAGE_SIZE >= docs.data.total}
                  onClick={() => update({ page: String(page + 1) }, false)}
                >
                  Next
                </button>
              </nav>
            )}
          </>
        )}
      </section>
    </>
  );
}
