import { Contact, Search, UserPen } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import type { DirectoryList, Program } from "../../api/types";
import { useApi } from "../../api/useApi";
import { useAuth } from "../../auth/AuthContext";
import { StatusMessage } from "../../components/StatusMessage";
import { PageHeader } from "../../components/ui";
import { FacultyCard } from "./FacultyCard";

export function Directory() {
  const { user } = useAuth();
  const [params, setParams] = useSearchParams();
  const get = (k: string) => params.get(k) ?? "";
  const [search, setSearch] = useState(get("q"));

  function update(changes: Record<string, string>) {
    const next = new URLSearchParams(params);
    for (const [k, v] of Object.entries(changes)) {
      if (v) next.set(k, v);
      else next.delete(k);
    }
    setParams(next, { replace: true });
  }

  // Debounce the search box so we don't query on every keystroke.
  useEffect(() => {
    const t = setTimeout(() => {
      if (search.trim() !== get("q")) update({ q: search.trim() });
    }, 300);
    return () => clearTimeout(t);
  }, [search]); // only the typed text should trigger this

  const programs = useApi<Program[]>("/academics/programs");
  const departments = useApi<string[]>("/directory/departments");
  const query = new URLSearchParams({ limit: "100" });
  for (const k of ["q", "program_id", "branch_id", "department"]) if (get(k)) query.set(k, get(k));
  const faculty = useApi<DirectoryList>(`/directory/faculty?${query}`);

  const activePrograms = (programs.data ?? []).filter((p) => p.is_active);
  const program = activePrograms.find((p) => String(p.id) === get("program_id"));
  const filtering = ["q", "program_id", "department"].some((k) => get(k));

  return (
    <>
      <PageHeader
        icon={Contact}
        title="Faculty directory"
        description="Find faculty members, what they teach, their office hours and how to reach them."
        actions={
          user?.role === "faculty" && (
            <Link to="/directory/me/edit" className="btn btn--secondary">
              <UserPen size={17} aria-hidden="true" />
              Edit my profile
            </Link>
          )
        }
      />

      <form className="filters filters--library" role="search" aria-label="Search the directory" onSubmit={(e) => e.preventDefault()}>
        <div className="field field--grow">
          <label htmlFor="dir-search">Search</label>
          <div className="input-icon">
            <Search size={17} aria-hidden="true" />
            <input id="dir-search" type="search" placeholder="Name, department or title…" value={search} onChange={(e) => setSearch(e.target.value)} />
          </div>
        </div>
        <div className="field">
          <label htmlFor="dir-program">Teaches in</label>
          <select id="dir-program" value={get("program_id")} onChange={(e) => update({ program_id: e.target.value, branch_id: "" })}>
            <option value="">Any program</option>
            {activePrograms.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name} ({p.code})
              </option>
            ))}
          </select>
        </div>
        {program && program.branch_mode !== "none" && (
          <div className="field">
            <label htmlFor="dir-branch">{program.branch_label ?? "Branch"}</label>
            <select id="dir-branch" value={get("branch_id")} onChange={(e) => update({ branch_id: e.target.value })}>
              <option value="">Any</option>
              {program.branches.filter((b) => b.is_active).map((b) => (
                <option key={b.id} value={b.id}>
                  {b.code}
                </option>
              ))}
            </select>
          </div>
        )}
        <div className="field">
          <label htmlFor="dir-department">Department</label>
          <select id="dir-department" value={get("department")} onChange={(e) => update({ department: e.target.value })}>
            <option value="">All departments</option>
            {(departments.data ?? []).map((d) => (
              <option key={d} value={d}>
                {d}
              </option>
            ))}
          </select>
        </div>
      </form>

      {faculty.loading && !faculty.data && <StatusMessage kind="loading" title="Loading the directory…" />}
      {faculty.error && (
        <StatusMessage kind="error" title="Couldn't load the directory" onRetry={faculty.reload}>
          {faculty.error.message}
        </StatusMessage>
      )}
      {faculty.data && faculty.data.items.length === 0 && (
        <StatusMessage kind="empty" icon={Contact} title={filtering ? "No faculty match your search" : "No faculty listed yet"}>
          {filtering ? "Try a different name or remove a filter." : "Faculty accounts will appear here once they're created."}
        </StatusMessage>
      )}
      {faculty.data && faculty.data.items.length > 0 && (
        <>
          <p className="result-count" aria-live="polite">
            {faculty.data.total} faculty member{faculty.data.total === 1 ? "" : "s"}
          </p>
          <div className="card-grid card-grid--wide">
            {faculty.data.items.map((f) => (
              <FacultyCard key={f.id} f={f} canEdit={user?.role === "admin" || f.id === user?.id} />
            ))}
          </div>
        </>
      )}
    </>
  );
}
