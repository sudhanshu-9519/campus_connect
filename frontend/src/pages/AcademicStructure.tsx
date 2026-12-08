import { useState, type FormEvent, type ReactNode } from "react";
import { apiPatch, apiPost, ApiError } from "../api/client";
import type { BranchMode, Program, Subject } from "../api/types";
import { useApi } from "../api/useApi";
import { useAuth } from "../auth/AuthContext";
import { pluralize } from "../auth/format";
import { Building2 } from "lucide-react";
import { StatusMessage } from "../components/StatusMessage";
import { PageHeader } from "../components/ui";

type Notice = { ok: boolean; text: string } | null;

const MODE_LABELS: Record<BranchMode, string> = {
  required: "Required – every student has one",
  optional: "Optional – students may not have one yet",
  none: "None – no branches",
};

export function AcademicStructure() {
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";
  const programs = useApi<Program[]>("/academics/programs");
  const [notice, setNotice] = useState<Notice>(null);

  /** Run an admin action, show the result, and refresh the data. */
  async function run(action: () => Promise<unknown>, success: string): Promise<boolean> {
    setNotice(null);
    try {
      await action();
      setNotice({ ok: true, text: success });
      programs.reload();
      return true;
    } catch (e) {
      setNotice({ ok: false, text: e instanceof ApiError ? e.message : "That didn't work. Please try again." });
      return false;
    }
  }

  return (
    <>
      <PageHeader
        icon={Building2}
        title="Academic structure"
        description={
          isAdmin
            ? "Add or deactivate programs, branches, semesters and subjects. Nothing is deleted, so existing users and documents keep working."
            : "Programs offered and how they are divided."
        }
      />

      <div aria-live="polite">
        {notice && (
          <p className={notice.ok ? "form-success" : "field-error"} role={notice.ok ? "status" : "alert"}>
            {notice.text}
          </p>
        )}
      </div>

      {isAdmin && <NewProgramForm run={run} />}

      {programs.loading && !programs.data && <StatusMessage kind="loading" title="Loading programs…" />}
      {programs.error && (
        <StatusMessage kind="error" title="Couldn't load programs" onRetry={programs.reload}>
          {programs.error.message}
        </StatusMessage>
      )}
      {programs.data && programs.data.length === 0 && (
        <StatusMessage kind="empty" title="No programs yet">
          Run the seed command described in the README to add B.Tech, MBA and BCA.
        </StatusMessage>
      )}

      <div className="stack">
        {programs.data?.map((p) => (isAdmin ? <ProgramAdmin key={p.id} p={p} run={run} /> : <ProgramView key={p.id} p={p} />))}
      </div>
    </>
  );
}

type Run = (action: () => Promise<unknown>, success: string) => Promise<boolean>;

function ActiveTag({ active }: { active: boolean }) {
  return active ? null : <span className="tag tag--archived">Inactive</span>;
}

// --- Read-only view (faculty) ---------------------------------------------------------

function ProgramView({ p }: { p: Program }) {
  return (
    <section className="card" aria-labelledby={`program-${p.id}`}>
      <h2 id={`program-${p.id}`}>
        {p.name} <span className="muted">({p.code})</span> <ActiveTag active={p.is_active} />
      </h2>
      <p className="muted">{p.semesters.filter((s) => s.is_active).length} semesters</p>
      {p.branch_mode === "none" ? (
        <p>No branches — all students share one curriculum.</p>
      ) : (
        <>
          <h3>
            {pluralize(p.branch_label ?? "Branch")} <span className="muted">({p.branch_mode === "required" ? "required" : "optional"})</span>
          </h3>
          <ul className="chip-list">
            {p.branches.filter((b) => b.is_active).map((b) => (
              <li key={b.id} className="chip" title={b.name}>
                {b.code} · {b.name}
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}

// --- Admin editing --------------------------------------------------------------------

function NewProgramForm({ run }: { run: Run }) {
  const [open, setOpen] = useState(false);
  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [mode, setMode] = useState<BranchMode>("none");
  const [semesters, setSemesters] = useState(6);

  if (!open)
    return (
      <p>
        <button type="button" className="btn btn--primary" onClick={() => setOpen(true)}>
          Add program
        </button>
      </p>
    );

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    const ok = await run(() => apiPost("/admin/academics/programs", { code: code.trim(), name: name.trim(), branch_mode: mode, semesters }), `Added ${code.trim().toUpperCase()}.`);
    if (ok) {
      setOpen(false);
      setCode("");
      setName("");
    }
  }

  return (
    <form className="card form form--grid form-panel" onSubmit={onSubmit} aria-labelledby="new-program-heading">
      <h2 id="new-program-heading" className="form--span">
        New program
      </h2>
      <div className="field">
        <label htmlFor="np-code">Code</label>
        <input id="np-code" required maxLength={20} pattern="[A-Za-z0-9][A-Za-z0-9_\-]*" value={code} onChange={(e) => setCode(e.target.value)} aria-describedby="np-code-hint" />
        <p id="np-code-hint" className="field-hint">Short and permanent, e.g. BSC. Letters and numbers only.</p>
      </div>
      <div className="field">
        <label htmlFor="np-name">Name</label>
        <input id="np-name" required minLength={2} maxLength={120} value={name} onChange={(e) => setName(e.target.value)} />
      </div>
      <div className="field">
        <label htmlFor="np-mode">Branches</label>
        <select id="np-mode" value={mode} onChange={(e) => setMode(e.target.value as BranchMode)}>
          {(Object.keys(MODE_LABELS) as BranchMode[]).map((m) => (
            <option key={m} value={m}>
              {MODE_LABELS[m]}
            </option>
          ))}
        </select>
      </div>
      <div className="field">
        <label htmlFor="np-sems">Number of semesters</label>
        <input id="np-sems" type="number" min={1} max={12} value={semesters} onChange={(e) => setSemesters(Number(e.target.value))} />
      </div>
      <div className="form-actions form--span">
        <button type="submit" className="btn btn--primary">
          Create program
        </button>
        <button type="button" className="btn btn--secondary" onClick={() => setOpen(false)}>
          Cancel
        </button>
      </div>
    </form>
  );
}

function ProgramAdmin({ p, run }: { p: Program; run: Run }) {
  const label = p.branch_label ?? "Branch";
  return (
    <section className={`card program-admin ${p.is_active ? "" : "is-inactive"}`} aria-labelledby={`program-${p.id}`}>
      <div className="program-admin__head">
        <h2 id={`program-${p.id}`}>
          {p.name} <span className="muted">({p.code})</span> <ActiveTag active={p.is_active} />
        </h2>
        <button
          type="button"
          className="btn btn--secondary btn--small"
          onClick={() =>
            run(() => apiPatch(`/admin/academics/programs/${p.id}`, { is_active: !p.is_active }), `${p.code} ${p.is_active ? "deactivated" : "reactivated"}.`)
          }
        >
          {p.is_active ? "Deactivate program" : "Reactivate program"}
        </button>
      </div>

      <ProgramSettings p={p} run={run} />

      {p.branch_mode !== "none" && (
        <Section title={pluralize(label)}>
          <ul className="item-list">
            {p.branches.map((b) => (
              <li key={b.id} className={b.is_active ? "" : "is-inactive"}>
                <InlineRename
                  label={`${label} ${b.code} name`}
                  value={b.name}
                  prefix={b.code}
                  onSave={(name) => run(() => apiPatch(`/admin/academics/branches/${b.id}`, { name }), `Renamed ${b.code}.`)}
                />
                <ActiveTag active={b.is_active} />
                <button
                  type="button"
                  className="btn btn--secondary btn--small"
                  aria-label={`${b.is_active ? "Deactivate" : "Reactivate"} ${b.code}`}
                  onClick={() => run(() => apiPatch(`/admin/academics/branches/${b.id}`, { is_active: !b.is_active }), `${b.code} ${b.is_active ? "deactivated" : "reactivated"}.`)}
                >
                  {b.is_active ? "Deactivate" : "Reactivate"}
                </button>
              </li>
            ))}
          </ul>
          <AddCodeName
            what={label}
            onAdd={(code, name) => run(() => apiPost(`/admin/academics/programs/${p.id}/branches`, { code, name }), `Added ${label.toLowerCase()} ${code.toUpperCase()}.`)}
          />
        </Section>
      )}

      <Section title="Semesters">
        <ul className="chip-list">
          {p.semesters.map((s) => (
            <li key={s.id}>
              <button
                type="button"
                className={`chip chip--toggle ${s.is_active ? "" : "is-inactive"}`}
                aria-pressed={s.is_active}
                aria-label={`Semester ${s.number}, ${s.is_active ? "active" : "inactive"}. Click to ${s.is_active ? "deactivate" : "reactivate"}.`}
                onClick={() => run(() => apiPatch(`/admin/academics/semesters/${s.id}`, { is_active: !s.is_active }), `Semester ${s.number} ${s.is_active ? "deactivated" : "reactivated"}.`)}
              >
                Sem {s.number}
              </button>
            </li>
          ))}
          <li>
            <button type="button" className="btn btn--secondary btn--small" onClick={() => run(() => apiPost(`/admin/academics/programs/${p.id}/semesters`), `Added semester ${p.semesters.length + 1}.`)}>
              Add semester
            </button>
          </li>
        </ul>
        <p className="field-hint">Click a semester to deactivate or reactivate it.</p>
      </Section>

      <SubjectsAdmin p={p} run={run} />
    </section>
  );
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="program-admin__section">
      <h3>{title}</h3>
      {children}
    </div>
  );
}

function ProgramSettings({ p, run }: { p: Program; run: Run }) {
  const [editing, setEditing] = useState(false);
  const [name, setName] = useState(p.name);
  const [mode, setMode] = useState<BranchMode>(p.branch_mode);
  const [label, setLabel] = useState(p.branch_label ?? "");

  if (!editing)
    return (
      <p className="muted">
        {MODE_LABELS[p.branch_mode]}
        {p.branch_label ? ` · called “${p.branch_label}”` : ""} ·{" "}
        <button type="button" className="link-button" onClick={() => setEditing(true)} aria-label={`Edit settings for ${p.code}`}>
          Edit settings
        </button>
      </p>
    );

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    const ok = await run(
      () => apiPatch(`/admin/academics/programs/${p.id}`, { name: name.trim(), branch_mode: mode, branch_label: mode === "none" ? null : label.trim() || null }),
      `Saved ${p.code}.`,
    );
    if (ok) setEditing(false);
  }

  return (
    <form className="form form--grid" onSubmit={onSubmit}>
      <div className="field">
        <label htmlFor={`ps-name-${p.id}`}>Name</label>
        <input id={`ps-name-${p.id}`} required minLength={2} value={name} onChange={(e) => setName(e.target.value)} />
      </div>
      <div className="field">
        <label htmlFor={`ps-mode-${p.id}`}>Branches</label>
        <select id={`ps-mode-${p.id}`} value={mode} onChange={(e) => setMode(e.target.value as BranchMode)}>
          {(Object.keys(MODE_LABELS) as BranchMode[]).map((m) => (
            <option key={m} value={m}>
              {MODE_LABELS[m]}
            </option>
          ))}
        </select>
      </div>
      {mode !== "none" && (
        <div className="field">
          <label htmlFor={`ps-label-${p.id}`}>Called</label>
          <input id={`ps-label-${p.id}`} placeholder="Branch" maxLength={40} value={label} onChange={(e) => setLabel(e.target.value)} />
        </div>
      )}
      <div className="form-actions form--span">
        <button type="submit" className="btn btn--primary btn--small">
          Save
        </button>
        <button type="button" className="btn btn--secondary btn--small" onClick={() => setEditing(false)}>
          Cancel
        </button>
      </div>
    </form>
  );
}

function InlineRename({ label, value, prefix, onSave }: { label: string; value: string; prefix: string; onSave: (v: string) => Promise<boolean> }) {
  const [editing, setEditing] = useState(false);
  const [text, setText] = useState(value);
  if (!editing)
    return (
      <span className="item-list__name">
        <strong>{prefix}</strong> · {value}{" "}
        <button type="button" className="link-button" onClick={() => setEditing(true)} aria-label={`Rename ${prefix}`}>
          Rename
        </button>
      </span>
    );
  return (
    <form
      className="inline-form"
      onSubmit={async (e) => {
        e.preventDefault();
        if (text.trim().length >= 2 && (await onSave(text.trim()))) setEditing(false);
      }}
    >
      <strong>{prefix}</strong>
      <label className="visually-hidden" htmlFor={`rename-${prefix}`}>
        {label}
      </label>
      <input id={`rename-${prefix}`} value={text} onChange={(e) => setText(e.target.value)} minLength={2} required autoFocus />
      <button type="submit" className="btn btn--primary btn--small">
        Save
      </button>
      <button type="button" className="btn btn--secondary btn--small" onClick={() => setEditing(false)}>
        Cancel
      </button>
    </form>
  );
}

function AddCodeName({ what, onAdd }: { what: string; onAdd: (code: string, name: string) => Promise<boolean> }) {
  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const id = what.toLowerCase().replace(/\s+/g, "-");
  return (
    <form
      className="inline-form"
      onSubmit={async (e) => {
        e.preventDefault();
        if (await onAdd(code.trim(), name.trim())) {
          setCode("");
          setName("");
        }
      }}
    >
      <label className="visually-hidden" htmlFor={`add-${id}-code`}>
        New {what.toLowerCase()} code
      </label>
      <input id={`add-${id}-code`} placeholder="Code" required maxLength={20} size={8} value={code} onChange={(e) => setCode(e.target.value)} />
      <label className="visually-hidden" htmlFor={`add-${id}-name`}>
        New {what.toLowerCase()} name
      </label>
      <input id={`add-${id}-name`} placeholder="Name" required minLength={2} maxLength={120} value={name} onChange={(e) => setName(e.target.value)} />
      <button type="submit" className="btn btn--secondary btn--small">
        Add {what.toLowerCase()}
      </button>
    </form>
  );
}

function SubjectsAdmin({ p, run }: { p: Program; run: Run }) {
  const [open, setOpen] = useState(false);
  return (
    <details className="program-admin__section" open={open} onToggle={(e) => setOpen((e.target as HTMLDetailsElement).open)}>
      <summary>
        <h3 className="inline-heading">Subjects</h3>
      </summary>
      {open && <SubjectsPanel p={p} run={run} />}
    </details>
  );
}

/** Mounted only while the Subjects section is open, so subjects load on demand. */
function SubjectsPanel({ p, run }: { p: Program; run: Run }) {
  const subjects = useApi<Subject[]>(`/academics/subjects?program_id=${p.id}`);
  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [semesterId, setSemesterId] = useState<string>("");
  const [branchId, setBranchId] = useState<string>("");

  const semNumber = (id: number) => p.semesters.find((s) => s.id === id)?.number ?? "?";
  const branchCode = (id: number | null) => (id === null ? "All" : (p.branches.find((b) => b.id === id)?.code ?? "?"));
  const list = subjects.data ?? [];

  async function act(action: () => Promise<unknown>, success: string) {
    const ok = await run(action, success);
    if (ok) subjects.reload();
    return ok;
  }

  return (
    <>
      {subjects.loading && !subjects.data && <StatusMessage kind="loading" title="Loading subjects…" />}
      {subjects.error && (
        <StatusMessage kind="error" title="Couldn't load subjects" onRetry={subjects.reload}>
          {subjects.error.message}
        </StatusMessage>
      )}
      {list.length > 0 && (
        <div className="table-wrap">
          <table className="table">
            <caption className="visually-hidden">Subjects in {p.code}</caption>
            <thead>
              <tr>
                <th scope="col">Code</th>
                <th scope="col">Name</th>
                {p.branch_mode !== "none" && <th scope="col">{p.branch_label ?? "Branch"}</th>}
                <th scope="col">Semester</th>
                <th scope="col">
                  <span className="visually-hidden">Actions</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {list.map((s) => (
                <tr key={s.id} className={s.is_active ? "" : "is-inactive"}>
                  <td>{s.code}</td>
                  <td>
                    {s.name} <ActiveTag active={s.is_active} />
                  </td>
                  {p.branch_mode !== "none" && <td>{branchCode(s.branch_id)}</td>}
                  <td>{semNumber(s.semester_id)}</td>
                  <td>
                    <button
                      type="button"
                      className="btn btn--secondary btn--small"
                      aria-label={`${s.is_active ? "Deactivate" : "Reactivate"} ${s.code}`}
                      onClick={() => act(() => apiPatch(`/admin/academics/subjects/${s.id}`, { is_active: !s.is_active }), `${s.code} ${s.is_active ? "deactivated" : "reactivated"}.`)}
                    >
                      {s.is_active ? "Deactivate" : "Reactivate"}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <form
          className="inline-form"
          onSubmit={async (e) => {
            e.preventDefault();
            const ok = await act(
              () =>
                apiPost("/admin/academics/subjects", {
                  program_id: p.id,
                  semester_id: Number(semesterId),
                  branch_id: branchId ? Number(branchId) : null,
                  code: code.trim(),
                  name: name.trim(),
                }),
              `Added subject ${code.trim().toUpperCase()}.`,
            );
            if (!ok) return;
            setCode("");
            setName("");
          }}
        >
          <label className="visually-hidden" htmlFor={`sub-code-${p.id}`}>New subject code</label>
          <input id={`sub-code-${p.id}`} placeholder="Code" required size={8} maxLength={20} value={code} onChange={(e) => setCode(e.target.value)} />
          <label className="visually-hidden" htmlFor={`sub-name-${p.id}`}>New subject name</label>
          <input id={`sub-name-${p.id}`} placeholder="Name" required minLength={2} value={name} onChange={(e) => setName(e.target.value)} />
          <label className="visually-hidden" htmlFor={`sub-sem-${p.id}`}>Semester</label>
          <select id={`sub-sem-${p.id}`} required value={semesterId} onChange={(e) => setSemesterId(e.target.value)}>
            <option value="">Semester…</option>
            {p.semesters.filter((s) => s.is_active).map((s) => (
              <option key={s.id} value={s.id}>
                Sem {s.number}
              </option>
            ))}
          </select>
          {p.branch_mode !== "none" && (
            <>
              <label className="visually-hidden" htmlFor={`sub-branch-${p.id}`}>{p.branch_label ?? "Branch"}</label>
              <select id={`sub-branch-${p.id}`} value={branchId} onChange={(e) => setBranchId(e.target.value)}>
                <option value="">All {pluralize((p.branch_label ?? "branch").toLowerCase())}</option>
                {p.branches.filter((b) => b.is_active).map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.code}
                  </option>
                ))}
              </select>
            </>
          )}
          <button type="submit" className="btn btn--secondary btn--small">
            Add subject
          </button>
        </form>
    </>
  );
}
