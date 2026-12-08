import { Megaphone, Pencil, TriangleAlert } from "lucide-react";
import { useState, type FormEvent } from "react";
import { BackLink, PageHeader } from "../../components/ui";
import { Link, useNavigate, useParams } from "react-router-dom";
import { apiDelete, apiPatch, apiPost, ApiError } from "../../api/client";
import type { Announcement, DocumentOptions } from "../../api/types";
import { useApi } from "../../api/useApi";
import { useAuth } from "../../auth/AuthContext";
import { pluralize } from "../../auth/format";
import { StatusMessage } from "../../components/StatusMessage";
import { fromLocalInput, STATE_LABELS, toLocalInput } from "./format";

type Mode = "now" | "schedule" | "draft";
type Errors = Partial<Record<"title" | "body" | "program" | "branch" | "semester" | "publish" | "expires", string>>;

const toId = (v: string): number | null => (v === "" ? null : Number(v));

/** /announcements/new and /announcements/:id/edit */
export function AnnouncementFormPage() {
  const { id } = useParams();
  return id ? <EditLoader id={id} /> : <CreateLoader />;
}

function CreateLoader() {
  const options = useApi<DocumentOptions>("/documents/options");
  if (options.loading) return <StatusMessage kind="loading" title="Loading…" />;
  if (!options.data) return <StatusMessage kind="error" title="Couldn't load the form" onRetry={options.reload}>{options.error?.message}</StatusMessage>;
  return <AnnouncementForm options={options.data} existing={null} />;
}

function EditLoader({ id }: { id: string }) {
  const options = useApi<DocumentOptions>("/documents/options");
  const existing = useApi<Announcement>(`/announcements/${id}`);
  if (options.loading || existing.loading) return <StatusMessage kind="loading" title="Loading…" />;
  const err = options.error ?? existing.error;
  if (err || !options.data || !existing.data)
    return <StatusMessage kind="error" title={err?.status === 404 ? "Announcement not found" : "Couldn't load the form"}>{err?.message}</StatusMessage>;
  if (!existing.data.can_manage) return <StatusMessage kind="error" title="You can't edit this announcement">It's outside your scope.</StatusMessage>;
  return <AnnouncementForm options={options.data} existing={existing.data} />;
}

function initialMode(a: Announcement | null): Mode {
  if (!a) return "now";
  if (a.status === "draft") return "draft";
  return a.state === "scheduled" ? "schedule" : "now";
}

function AnnouncementForm({ options, existing }: { options: DocumentOptions; existing: Announcement | null }) {
  const navigate = useNavigate();
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";
  const single = !isAdmin && options.programs.length === 1 ? options.programs[0] : null;

  const [title, setTitle] = useState(existing?.title ?? "");
  const [body, setBody] = useState(existing?.body ?? "");
  const [programId, setProgramId] = useState<number | null>(existing ? (existing.program?.id ?? null) : (single?.id ?? null));
  const [branchId, setBranchId] = useState<number | null>(existing?.branch?.id ?? null);
  const [semesterId, setSemesterId] = useState<number | null>(existing?.semester?.id ?? null);
  const [mode, setMode] = useState<Mode>(initialMode(existing));
  const [publishAt, setPublishAt] = useState(existing?.state === "scheduled" ? toLocalInput(existing.publish_at) : "");
  const [hasExpiry, setHasExpiry] = useState(!!existing?.expires_at);
  const [expiresAt, setExpiresAt] = useState(toLocalInput(existing?.expires_at ?? null));
  const [errors, setErrors] = useState<Errors>({});
  const [serverError, setServerError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const program = options.programs.find((p) => p.id === programId) ?? null;
  const branchLabel = program?.branch_label ?? "Branch";

  function validate(): Errors {
    const e: Errors = {};
    const now = Date.now();
    if (title.trim().length < 3) e.title = "Enter a title (at least 3 characters).";
    if (!body.trim()) e.body = "Write the announcement.";
    if (!isAdmin && !program) e.program = "Choose a program.";
    if (program) {
      if (program.branch_mode !== "none" && branchId === null && !program.manage_all_branches) e.branch = `Choose a ${branchLabel.toLowerCase()} you teach.`;
      if (semesterId === null && !program.manage_all_semesters) e.semester = "Choose a semester you teach.";
    }
    if (mode === "schedule") {
      if (!publishAt) e.publish = "Choose when it should go live.";
      else if (new Date(publishAt).getTime() <= now) e.publish = "Choose a time in the future.";
    }
    if (hasExpiry) {
      if (!expiresAt) e.expires = "Choose when it should be removed.";
      else if (new Date(expiresAt).getTime() <= now) e.expires = "Choose a time in the future.";
      else if (mode === "schedule" && publishAt && new Date(expiresAt) <= new Date(publishAt)) e.expires = "Must be after the publish time.";
    }
    return e;
  }

  async function save(overrideStatus?: "archived" | "published") {
    setSaving(true);
    setServerError(null);
    try {
      if (overrideStatus && existing) {
        await apiPatch<Announcement>(`/announcements/${existing.id}`, { status: overrideStatus });
        navigate("/announcements?view=manage", { state: { message: overrideStatus === "archived" ? "Announcement archived." : "Announcement restored." } });
        return;
      }
      const payload: Record<string, unknown> = {
        title: title.trim(),
        body: body.trim(),
        program_id: programId,
        branch_id: programId === null ? null : branchId,
        semester_id: programId === null ? null : semesterId,
        status: mode === "draft" ? "draft" : "published",
        expires_at: hasExpiry ? fromLocalInput(expiresAt) : null,
      };
      if (mode === "schedule") payload.publish_at = fromLocalInput(publishAt);
      else if (mode === "draft") payload.publish_at = null;
      else if (!existing || existing.state !== "active") payload.publish_at = null; // server stamps "now"

      if (existing) {
        await apiPatch<Announcement>(`/announcements/${existing.id}`, payload);
      } else {
        await apiPost<Announcement>("/announcements", payload);
      }
      const message = mode === "draft" ? "Draft saved." : mode === "schedule" ? "Announcement scheduled." : "Announcement published.";
      navigate(mode === "now" ? "/announcements" : "/announcements?view=manage", { state: { message } });
    } catch (err) {
      setServerError(err instanceof ApiError ? err.message : "Couldn't save the announcement.");
      setSaving(false);
    }
  }

  function onSubmit(ev: FormEvent) {
    ev.preventDefault();
    const e = validate();
    setErrors(e);
    if (Object.keys(e).length) {
      document.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus();
      return;
    }
    void save();
  }

  const invalid = (n: keyof Errors) => ({ "aria-invalid": !!errors[n], "aria-describedby": errors[n] ? `${n}-error` : undefined });
  const fieldError = (n: keyof Errors) => (errors[n] ? <p id={`${n}-error`} className="field-error">{errors[n]}</p> : null);

  return (
    <>
      <BackLink to="/announcements?view=manage">Back to announcements</BackLink>
      <PageHeader
        icon={existing ? Pencil : Megaphone}
        title={existing ? "Edit announcement" : "New announcement"}
        actions={existing && <span className={`tag tag--state tag--${existing.state}`}>{STATE_LABELS[existing.state]}</span>}
      />

      {serverError && (
        <div className="status status--error" role="alert">
          <span className="status__icon" aria-hidden="true">
            <TriangleAlert size={20} />
          </span>
          <p className="status__title">{serverError}</p>
        </div>
      )}

      <form className="card form form--grid" onSubmit={onSubmit} noValidate>
        <div className="field form--span">
          <label htmlFor="a-title">Title</label>
          <input id="a-title" value={title} maxLength={200} onChange={(e) => setTitle(e.target.value)} {...invalid("title")} />
          {fieldError("title")}
        </div>
        <div className="field form--span">
          <label htmlFor="a-body">Message</label>
          <textarea id="a-body" rows={6} maxLength={10000} value={body} onChange={(e) => setBody(e.target.value)} {...invalid("body")} />
          {fieldError("body")}
        </div>

        <fieldset className="fieldset form--span">
          <legend>Who should see it?</legend>
          <div className="form--grid">
            <div className="field">
              <label htmlFor="a-program">Program</label>
              <select
                id="a-program"
                value={programId ?? ""}
                onChange={(e) => {
                  setProgramId(toId(e.target.value));
                  setBranchId(null);
                  setSemesterId(null);
                }}
                {...invalid("program")}
              >
                <option value="">{isAdmin ? "Everyone (all programs)" : "Choose…"}</option>
                {options.programs.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name} ({p.code})
                  </option>
                ))}
              </select>
              {fieldError("program")}
            </div>
            {program && program.branch_mode !== "none" && (
              <div className="field">
                <label htmlFor="a-branch">{branchLabel}</label>
                <select id="a-branch" value={branchId ?? ""} onChange={(e) => setBranchId(toId(e.target.value))} {...invalid("branch")}>
                  <option value="">{program.manage_all_branches ? `All ${pluralize(branchLabel.toLowerCase())}` : "Choose…"}</option>
                  {program.branches.map((b) => (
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
                <label htmlFor="a-semester">Semester</label>
                <select id="a-semester" value={semesterId ?? ""} onChange={(e) => setSemesterId(toId(e.target.value))} {...invalid("semester")}>
                  <option value="">{program.manage_all_semesters ? "All semesters" : "Choose…"}</option>
                  {program.semesters.map((s) => (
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

        <fieldset className="fieldset form--span">
          <legend>When</legend>
          <div className="radio-list">
            {(
              [
                ["now", existing?.state === "active" ? "Keep live" : "Publish now"],
                ["schedule", "Schedule for later"],
                ["draft", "Save as draft (not visible)"],
              ] as [Mode, string][]
            ).map(([value, label]) => (
              <label key={value} className="radio">
                <input type="radio" name="mode" value={value} checked={mode === value} onChange={() => setMode(value)} />
                {label}
              </label>
            ))}
          </div>
          {mode === "schedule" && (
            <div className="field">
              <label htmlFor="a-publish">Go live at</label>
              <input id="a-publish" type="datetime-local" value={publishAt} onChange={(e) => setPublishAt(e.target.value)} {...invalid("publish")} />
              {fieldError("publish")}
            </div>
          )}
          <div className="field field--checkbox">
            <input id="a-has-expiry" type="checkbox" checked={hasExpiry} onChange={(e) => setHasExpiry(e.target.checked)} />
            <label htmlFor="a-has-expiry">Remove automatically after a date</label>
          </div>
          {hasExpiry && (
            <div className="field">
              <label htmlFor="a-expires">Remove at</label>
              <input id="a-expires" type="datetime-local" value={expiresAt} onChange={(e) => setExpiresAt(e.target.value)} {...invalid("expires")} />
              {fieldError("expires")}
            </div>
          )}
          <p className="field-hint">Times are in your local timezone.</p>
        </fieldset>

        <div className="form-actions form--span">
          <button type="submit" className="btn btn--primary" disabled={saving}>
            {saving ? "Saving…" : mode === "draft" ? "Save draft" : mode === "schedule" ? "Schedule" : existing ? "Save changes" : "Publish"}
          </button>
          {existing && existing.status !== "archived" && (
            <button
              type="button"
              className="btn btn--secondary"
              disabled={saving}
              onClick={() => window.confirm("Archive this announcement? It will disappear from everyone's feed.") && void save("archived")}
            >
              Archive
            </button>
          )}
          {existing && existing.status === "archived" && (
            <button type="button" className="btn btn--secondary" disabled={saving} onClick={() => void save("published")}>
              Restore
            </button>
          )}
          {existing && existing.status === "archived" && isAdmin && (
            <button
              type="button"
              className="btn btn--danger"
              disabled={saving}
              onClick={async () => {
                if (!window.confirm("Permanently delete this announcement? This cannot be undone.")) return;
                setSaving(true);
                try {
                  await apiDelete(`/announcements/${existing.id}`);
                  navigate("/announcements?view=manage", { state: { message: "Announcement deleted." } });
                } catch (err) {
                  setServerError(err instanceof ApiError ? err.message : "Couldn't delete the announcement.");
                  setSaving(false);
                }
              }}
            >
              Delete permanently
            </button>
          )}
          <Link to="/announcements?view=manage" className="btn btn--secondary">
            Cancel
          </Link>
        </div>
      </form>
    </>
  );
}
