import { CircleCheck, Contact, Palette, Settings, TriangleAlert } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { apiPatch, apiPost, ApiError } from "../api/client";
import { Avatar, PageHeader } from "../components/ui";
import type { User } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { formatAssignment, ROLE_LABELS } from "../auth/format";
import { ThemeSelector } from "../theme/ThemeSelector";

function Feedback({ result }: { result: { ok: boolean; message: string } | null }) {
  if (!result) return null;
  return (
    <p className={result.ok ? "form-success" : "field-error"} role={result.ok ? "status" : "alert"}>
      {result.ok ? <CircleCheck size={18} aria-hidden="true" /> : <TriangleAlert size={16} aria-hidden="true" />}
      {result.message}
    </p>
  );
}

export function Profile() {
  const { user, setUser } = useAuth();
  if (!user) return null;

  return (
    <>
      <PageHeader icon={Settings} title="Profile & settings" description="Your account details, academic scope and preferences." />

      <section className="card profile-hero" aria-labelledby="account-heading">
        <Avatar name={user.full_name} size="lg" />
        <div>
          <h2 id="account-heading">{user.full_name}</h2>
          <div className="profile-hero__meta">
            <span className={`badge badge--${user.role}`}>{ROLE_LABELS[user.role]}</span>
            <span>{user.email}</span>
          </div>
        </div>
      </section>

      <div className="card-grid card-grid--wide">
        <section className="card" aria-labelledby="appearance-heading">
          <h2 id="appearance-heading" className="card-title">
            <Palette size={18} aria-hidden="true" />
            Appearance
          </h2>
          <ThemeSelector />
        </section>
        <ScopeCard user={user} />
        {user.role === "faculty" && (
          <section className="card" aria-labelledby="directory-heading">
            <h2 id="directory-heading" className="card-title">
              <Contact size={18} aria-hidden="true" />
              Directory profile
            </h2>
            <p className="muted">Your office location, office hours and (if you choose) phone number, as students and colleagues see them.</p>
            <Link to="/directory/me/edit" className="btn btn--secondary">
              Edit directory profile
            </Link>
          </section>
        )}
        <NameForm user={user} onSaved={setUser} />
        <PasswordForm />
      </div>
    </>
  );
}

function ScopeCard({ user }: { user: User }) {
  return (
    <section className="card" aria-labelledby="scope-heading">
      <h2 id="scope-heading">Academic scope</h2>
      {user.role === "admin" && <p>Administrators can access every program, branch and semester.</p>}
      {user.role === "student" && (
        <dl className="details">
          <dt>Program</dt>
          <dd>{user.program ? `${user.program.name} (${user.program.code})` : "—"}</dd>
          {user.program?.branch_label && (
            <>
              <dt>{user.program.branch_label}</dt>
              <dd>{user.branch ? `${user.branch.name} (${user.branch.code})` : "Not chosen yet"}</dd>
            </>
          )}
          <dt>Semester</dt>
          <dd>{user.semester ? user.semester.number : "—"}</dd>
        </dl>
      )}
      {user.role === "faculty" &&
        (user.assignments.length === 0 ? (
          <p>You don't have any teaching assignments yet. Ask an administrator to add them.</p>
        ) : (
          <>
            <p className="muted">You teach in:</p>
            <ul className="chip-list">
              {user.assignments.map((a) => (
                <li key={a.id} className="chip">
                  {formatAssignment(a)}
                </li>
              ))}
            </ul>
          </>
        ))}
      <p className="muted small">Only an administrator can change your role or academic scope.</p>
    </section>
  );
}

function NameForm({ user, onSaved }: { user: User; onSaved: (u: User) => void }) {
  const [name, setName] = useState(user.full_name);
  const [saving, setSaving] = useState(false);
  const [result, setResult] = useState<{ ok: boolean; message: string } | null>(null);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (name.trim().length < 2) {
      setResult({ ok: false, message: "Name must be at least 2 characters." });
      return;
    }
    setSaving(true);
    setResult(null);
    try {
      onSaved(await apiPatch<User>("/auth/me", { full_name: name.trim() }));
      setResult({ ok: true, message: "Name updated." });
    } catch (err) {
      setResult({ ok: false, message: err instanceof ApiError ? err.message : "Couldn't save your name." });
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="card" aria-labelledby="name-heading">
      <h2 id="name-heading">Display name</h2>
      <form onSubmit={onSubmit} className="form" noValidate>
        <div className="field">
          <label htmlFor="full-name">Full name</label>
          <input id="full-name" value={name} onChange={(e) => setName(e.target.value)} maxLength={120} autoComplete="name" />
        </div>
        <Feedback result={result} />
        <button type="submit" className="btn btn--primary" disabled={saving}>
          {saving ? "Saving…" : "Save name"}
        </button>
      </form>
    </section>
  );
}

function PasswordForm() {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [saving, setSaving] = useState(false);
  const [result, setResult] = useState<{ ok: boolean; message: string } | null>(null);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (!current) return setResult({ ok: false, message: "Enter your current password." });
    if (next.length < 8 || !/[A-Za-z]/.test(next) || !/\d/.test(next))
      return setResult({ ok: false, message: "New password must be at least 8 characters with a letter and a number." });
    if (next !== confirm) return setResult({ ok: false, message: "The new passwords don't match." });

    setSaving(true);
    setResult(null);
    try {
      await apiPost("/auth/me/password", { current_password: current, new_password: next });
      setCurrent("");
      setNext("");
      setConfirm("");
      setResult({ ok: true, message: "Password changed. Other devices have been signed out." });
    } catch (err) {
      setResult({ ok: false, message: err instanceof ApiError ? err.message : "Couldn't change your password." });
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="card" aria-labelledby="password-heading">
      <h2 id="password-heading">Change password</h2>
      <form onSubmit={onSubmit} className="form" noValidate>
        <div className="field">
          <label htmlFor="current-password">Current password</label>
          <input id="current-password" type="password" autoComplete="current-password" value={current} onChange={(e) => setCurrent(e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor="new-password">New password</label>
          <input id="new-password" type="password" autoComplete="new-password" value={next} onChange={(e) => setNext(e.target.value)} aria-describedby="new-password-hint" />
          <p id="new-password-hint" className="field-hint">At least 8 characters, with a letter and a number.</p>
        </div>
        <div className="field">
          <label htmlFor="confirm-password">Confirm new password</label>
          <input id="confirm-password" type="password" autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} />
        </div>
        <Feedback result={result} />
        <button type="submit" className="btn btn--primary" disabled={saving}>
          {saving ? "Saving…" : "Change password"}
        </button>
      </form>
    </section>
  );
}
