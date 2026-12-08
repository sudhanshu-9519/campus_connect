import { useEffect, useRef, useState, type FormEvent } from "react";
import { apiPatch, apiPost, ApiError } from "../../api/client";
import type { AssignmentInput, Program, Role, User } from "../../api/types";
import { pluralize, ROLE_LABELS } from "../../auth/format";

interface Props {
  programs: Program[];
  editing: User | null; // null = create
  currentUserId: number;
  onSaved: (u: User) => void;
  onCancel: () => void;
}

type Errors = Partial<Record<"full_name" | "email" | "password" | "program" | "branch" | "semester" | "assignments", string>>;

const toId = (v: string): number | null => (v === "" ? null : Number(v));

export function UserForm({ programs, editing, currentUserId, onSaved, onCancel }: Props) {
  const isSelf = editing?.id === currentUserId;
  const [fullName, setFullName] = useState(editing?.full_name ?? "");
  const [email, setEmail] = useState(editing?.email ?? "");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<Role>(editing?.role ?? "student");
  const [isActive, setIsActive] = useState(editing?.is_active ?? true);
  const [programId, setProgramId] = useState<number | null>(editing?.program?.id ?? null);
  const [branchId, setBranchId] = useState<number | null>(editing?.branch?.id ?? null);
  const [semesterId, setSemesterId] = useState<number | null>(editing?.semester?.id ?? null);
  const [assignments, setAssignments] = useState<AssignmentInput[]>(
    editing?.assignments.map((a) => ({ program_id: a.program.id, branch_id: a.branch?.id ?? null, semester_id: a.semester?.id ?? null })) ?? [],
  );
  const [errors, setErrors] = useState<Errors>({});
  const [serverError, setServerError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const headingRef = useRef<HTMLHeadingElement>(null);

  useEffect(() => headingRef.current?.focus(), [editing?.id]);

  const activePrograms = programs.filter((p) => p.is_active);
  const program = programs.find((p) => p.id === programId) ?? null;
  const branchLabel = program?.branch_label ?? "Branch";

  function validate(): Errors {
    const e: Errors = {};
    if (fullName.trim().length < 2) e.full_name = "Enter the person's full name.";
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email.trim())) e.email = "Enter a valid email address.";
    if (!editing || password) {
      if (password.length < 8 || !/[A-Za-z]/.test(password) || !/\d/.test(password))
        e.password = "At least 8 characters, with a letter and a number.";
    }
    if (role === "student") {
      if (!program) e.program = "Choose a program.";
      else {
        if (program.branch_mode === "required" && !branchId) e.branch = `Choose a ${branchLabel.toLowerCase()}.`;
        if (!semesterId) e.semester = "Choose a semester.";
      }
    }
    if (role === "faculty" && assignments.some((a) => !a.program_id)) e.assignments = "Choose a program for every assignment.";
    return e;
  }

  async function onSubmit(ev: FormEvent) {
    ev.preventDefault();
    const e = validate();
    setErrors(e);
    setServerError(null);
    if (Object.keys(e).length) return;

    const isStudent = role === "student";
    const body: Record<string, unknown> = {
      full_name: fullName.trim(),
      email: email.trim(),
      role,
      is_active: isActive,
      program_id: isStudent ? programId : null,
      branch_id: isStudent ? branchId : null,
      semester_id: isStudent ? semesterId : null,
      assignments: role === "faculty" ? assignments : [],
    };
    if (password) body.password = password;
    if (isSelf) {
      delete body.role;
      delete body.is_active;
    }

    setSaving(true);
    try {
      const saved = editing ? await apiPatch<User>(`/admin/users/${editing.id}`, body) : await apiPost<User>("/admin/users", body);
      onSaved(saved);
    } catch (err) {
      setServerError(err instanceof ApiError ? err.message : "Couldn't save the user.");
    } finally {
      setSaving(false);
    }
  }

  function fieldProps(name: keyof Errors) {
    return {
      "aria-invalid": !!errors[name],
      "aria-describedby": errors[name] ? `${name}-error` : undefined,
    };
  }
  const fieldError = (name: keyof Errors) =>
    errors[name] ? (
      <p id={`${name}-error`} className="field-error">
        {errors[name]}
      </p>
    ) : null;

  return (
    <section className="card form-panel" aria-labelledby="user-form-heading">
      <h2 id="user-form-heading" ref={headingRef} tabIndex={-1}>
        {editing ? `Edit ${editing.full_name}` : "New user"}
      </h2>

      {serverError && (
        <div className="status status--error" role="alert">
          <p className="status__title">{serverError}</p>
        </div>
      )}

      <form onSubmit={onSubmit} noValidate className="form form--grid">
        <div className="field">
          <label htmlFor="uf-name">Full name</label>
          <input id="uf-name" value={fullName} onChange={(e) => setFullName(e.target.value)} maxLength={120} {...fieldProps("full_name")} />
          {fieldError("full_name")}
        </div>
        <div className="field">
          <label htmlFor="uf-email">Email</label>
          <input id="uf-email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} {...fieldProps("email")} />
          {fieldError("email")}
        </div>
        <div className="field">
          <label htmlFor="uf-password">{editing ? "Reset password (optional)" : "Initial password"}</label>
          <input
            id="uf-password"
            type="password"
            autoComplete="new-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            {...fieldProps("password")}
          />
          {fieldError("password")}
          {editing && <p className="field-hint">Resetting signs the user out everywhere.</p>}
        </div>
        <div className="field">
          <label htmlFor="uf-role">Role</label>
          <select id="uf-role" value={role} onChange={(e) => setRole(e.target.value as Role)} disabled={isSelf} aria-describedby={isSelf ? "uf-role-hint" : undefined}>
            {(["student", "faculty", "admin"] as Role[]).map((r) => (
              <option key={r} value={r}>
                {ROLE_LABELS[r]}
              </option>
            ))}
          </select>
          {isSelf && (
            <p id="uf-role-hint" className="field-hint">
              You can't change your own role.
            </p>
          )}
        </div>

        {role === "student" && (
          <fieldset className="fieldset form--span">
            <legend>Academic scope</legend>
            <div className="form--grid">
              <div className="field">
                <label htmlFor="uf-program">Program</label>
                <select
                  id="uf-program"
                  value={programId ?? ""}
                  onChange={(e) => {
                    setProgramId(toId(e.target.value));
                    setBranchId(null);
                    setSemesterId(null);
                  }}
                  {...fieldProps("program")}
                >
                  <option value="">Chooseâ€¦</option>
                  {activePrograms.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name} ({p.code})
                    </option>
                  ))}
                </select>
                {fieldError("program")}
              </div>
              {program && program.branch_mode !== "none" && (
                <div className="field">
                  <label htmlFor="uf-branch">
                    {branchLabel}
                    {program.branch_mode === "optional" && <span className="muted"> (optional)</span>}
                  </label>
                  <select id="uf-branch" value={branchId ?? ""} onChange={(e) => setBranchId(toId(e.target.value))} {...fieldProps("branch")}>
                    <option value="">{program.branch_mode === "optional" ? "None yet" : "Chooseâ€¦"}</option>
                    {program.branches.filter((b) => b.is_active).map((b) => (
                      <option key={b.id} value={b.id}>
                        {b.name} ({b.code})
                      </option>
                    ))}
                  </select>
                  {fieldError("branch")}
                </div>
              )}
              {program && (
                <div className="field">
                  <label htmlFor="uf-semester">Semester</label>
                  <select id="uf-semester" value={semesterId ?? ""} onChange={(e) => setSemesterId(toId(e.target.value))} {...fieldProps("semester")}>
                    <option value="">Chooseâ€¦</option>
                    {program.semesters.filter((s) => s.is_active).map((s) => (
                      <option key={s.id} value={s.id}>
                        Semester {s.number}
                      </option>
                    ))}
                  </select>
                  {fieldError("semester")}
                </div>
              )}
            </div>
          </fieldset>
        )}

        {role === "faculty" && (
          <fieldset className="fieldset form--span">
            <legend>Teaching assignments</legend>
            <p className="field-hint">Leave {"branch"}/semester as â€œAllâ€ to cover the whole program.</p>
            {assignments.length === 0 && <p className="muted">No assignments. This faculty member won't see any course material.</p>}
            {assignments.map((a, i) => {
              const p = programs.find((x) => x.id === a.program_id);
              const update = (patch: Partial<AssignmentInput>) =>
                setAssignments((list) => list.map((x, j) => (j === i ? { ...x, ...patch } : x)));
              return (
                <div key={i} className="assignment-row" role="group" aria-label={`Assignment ${i + 1}`}>
                  <div className="field">
                    <label htmlFor={`as-${i}-program`}>Program</label>
                    <select
                      id={`as-${i}-program`}
                      value={a.program_id || ""}
                      onChange={(e) => update({ program_id: Number(e.target.value), branch_id: null, semester_id: null })}
                    >
                      <option value="">Chooseâ€¦</option>
                      {activePrograms.map((x) => (
                        <option key={x.id} value={x.id}>
                          {x.code}
                        </option>
                      ))}
                    </select>
                  </div>
                  {p && p.branch_mode !== "none" && (
                    <div className="field">
                      <label htmlFor={`as-${i}-branch`}>{p.branch_label ?? "Branch"}</label>
                      <select id={`as-${i}-branch`} value={a.branch_id ?? ""} onChange={(e) => update({ branch_id: toId(e.target.value) })}>
                        <option value="">All {pluralize((p.branch_label ?? "branch").toLowerCase())}</option>
                        {p.branches.filter((b) => b.is_active).map((b) => (
                          <option key={b.id} value={b.id}>
                            {b.code}
                          </option>
                        ))}
                      </select>
                    </div>
                  )}
                  {p && (
                    <div className="field">
                      <label htmlFor={`as-${i}-semester`}>Semester</label>
                      <select id={`as-${i}-semester`} value={a.semester_id ?? ""} onChange={(e) => update({ semester_id: toId(e.target.value) })}>
                        <option value="">All semesters</option>
                        {p.semesters.filter((s) => s.is_active).map((s) => (
                          <option key={s.id} value={s.id}>
                            {s.number}
                          </option>
                        ))}
                      </select>
                    </div>
                  )}
                  <button
                    type="button"
                    className="btn btn--secondary btn--small assignment-row__remove"
                    onClick={() => setAssignments((list) => list.filter((_, j) => j !== i))}
                    aria-label={`Remove assignment ${i + 1}`}
                  >
                    Remove
                  </button>
                </div>
              );
            })}
            {fieldError("assignments")}
            <button
              type="button"
              className="btn btn--secondary btn--small"
              onClick={() => setAssignments((list) => [...list, { program_id: 0, branch_id: null, semester_id: null }])}
            >
              Add assignment
            </button>
          </fieldset>
        )}

        {role === "admin" && <p className="form--span muted">Admins can access every program, so they don't need a scope.</p>}

        {editing && (
          <div className="field field--checkbox form--span">
            <input id="uf-active" type="checkbox" checked={isActive} onChange={(e) => setIsActive(e.target.checked)} disabled={isSelf} />
            <label htmlFor="uf-active">Account is active</label>
            {!isSelf && !isActive && <p className="field-hint">Deactivated users are signed out and can't sign in.</p>}
          </div>
        )}

        <div className="form-actions form--span">
          <button type="submit" className="btn btn--primary" disabled={saving}>
            {saving ? "Savingâ€¦" : editing ? "Save changes" : "Create user"}
          </button>
          <button type="button" className="btn btn--secondary" onClick={onCancel}>
            Cancel
          </button>
        </div>
      </form>
    </section>
  );
}
