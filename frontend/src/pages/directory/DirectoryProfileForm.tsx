import { TriangleAlert, UserPen } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { apiPut, ApiError } from "../../api/client";
import type { DirectoryProfile } from "../../api/types";
import { useApi } from "../../api/useApi";
import { useAuth } from "../../auth/AuthContext";
import { StatusMessage } from "../../components/StatusMessage";
import { BackLink, PageHeader } from "../../components/ui";

const PHONE_RE = /^\+?[0-9][0-9 ()-]{5,19}$/;

/**
 * /directory/me/edit and /directory/:id/edit.
 * Faculty editing themselves use /directory/me; admins use /admin/directory/:id.
 */
export function DirectoryProfileFormPage() {
  const { id } = useParams();
  const { user } = useAuth();
  if (!user) return null;
  // /directory/me/edit has no :id param at all, so a missing id also means "me".
  const self = id === undefined || id === "me" || Number(id) === user.id;

  if (self && user.role === "faculty") return <Loader endpoint="/directory/me" self />;
  if (user.role === "admin" && !self) return <Loader endpoint={`/admin/directory/${id}`} self={false} />;
  return (
    <StatusMessage kind="error" title="You can't edit this profile">
      Only the faculty member and administrators can edit a directory profile.
    </StatusMessage>
  );
}

function Loader({ endpoint, self }: { endpoint: string; self: boolean }) {
  const { data, error, loading } = useApi<DirectoryProfile>(endpoint);
  if (loading) return <StatusMessage kind="loading" title="Loading profile…" />;
  if (error || !data)
    return <StatusMessage kind="error" title={error?.status === 404 ? "Faculty member not found" : "Couldn't load the profile"}>{error?.message}</StatusMessage>;
  return <ProfileForm endpoint={endpoint} initial={data} self={self} />;
}

type Errors = Partial<Record<"phone" | "show_phone", string>>;

function ProfileForm({ endpoint, initial, self }: { endpoint: string; initial: DirectoryProfile; self: boolean }) {
  const navigate = useNavigate();
  const [designation, setDesignation] = useState(initial.designation ?? "");
  const [department, setDepartment] = useState(initial.department ?? "");
  const [office, setOffice] = useState(initial.office_location ?? "");
  const [hours, setHours] = useState(initial.office_hours ?? "");
  const [bio, setBio] = useState(initial.bio ?? "");
  const [phone, setPhone] = useState(initial.phone ?? "");
  const [showPhone, setShowPhone] = useState(initial.show_phone);
  const [errors, setErrors] = useState<Errors>({});
  const [serverError, setServerError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  async function onSubmit(ev: FormEvent) {
    ev.preventDefault();
    const e: Errors = {};
    if (phone.trim() && !PHONE_RE.test(phone.trim())) e.phone = "Use digits, spaces, +, - or brackets.";
    if (showPhone && !phone.trim()) e.show_phone = "Add a phone number before choosing to share it.";
    setErrors(e);
    if (Object.keys(e).length) return;

    setSaving(true);
    setServerError(null);
    try {
      await apiPut<DirectoryProfile>(endpoint, {
        designation,
        department,
        office_location: office,
        office_hours: hours,
        bio,
        phone,
        show_phone: showPhone,
      });
      navigate(`/directory/${initial.user_id}`, { state: { message: "Directory profile saved." } });
    } catch (err) {
      setServerError(err instanceof ApiError ? err.message : "Couldn't save the profile.");
      setSaving(false);
    }
  }

  return (
    <>
      <BackLink to={`/directory/${initial.user_id}`}>Back to the profile</BackLink>
      <PageHeader
        icon={UserPen}
        title={self ? "Edit your directory profile" : `Edit ${initial.full_name}`}
        description="Everyone signed in can see this information, except a phone number you choose not to share."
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
        <div className="field">
          <label htmlFor="p-designation">Designation</label>
          <input id="p-designation" placeholder="e.g. Assistant Professor" maxLength={80} value={designation} onChange={(e) => setDesignation(e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor="p-department">Department</label>
          <input id="p-department" placeholder="e.g. Department of Mathematics" maxLength={120} value={department} onChange={(e) => setDepartment(e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor="p-office">Office location</label>
          <input id="p-office" placeholder="e.g. Block A, Room 214" maxLength={120} value={office} onChange={(e) => setOffice(e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor="p-hours">Office hours</label>
          <input id="p-hours" placeholder="e.g. Mon & Wed, 2–4 pm" maxLength={300} value={hours} onChange={(e) => setHours(e.target.value)} />
        </div>
        <div className="field form--span">
          <label htmlFor="p-bio">
            About <span className="muted">(optional)</span>
          </label>
          <textarea id="p-bio" rows={4} maxLength={1000} value={bio} onChange={(e) => setBio(e.target.value)} />
        </div>

        <fieldset className="fieldset form--span">
          <legend>Phone</legend>
          <div className="field">
            <label htmlFor="p-phone">
              Phone number <span className="muted">(optional)</span>
            </label>
            <input
              id="p-phone"
              type="tel"
              autoComplete="tel"
              maxLength={30}
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              aria-invalid={!!errors.phone}
              aria-describedby={errors.phone ? "p-phone-error" : undefined}
            />
            {errors.phone && (
              <p id="p-phone-error" className="field-error">
                {errors.phone}
              </p>
            )}
          </div>
          <div className="field field--checkbox">
            <input
              id="p-show-phone"
              type="checkbox"
              checked={showPhone}
              onChange={(e) => setShowPhone(e.target.checked)}
              aria-describedby={errors.show_phone ? "p-show-error" : "p-show-hint"}
            />
            <label htmlFor="p-show-phone">Show my phone number in the directory</label>
          </div>
          <p id="p-show-hint" className="field-hint">
            Off by default. When it's off, the number is never sent to anyone else — not just hidden on screen.
          </p>
          {errors.show_phone && (
            <p id="p-show-error" className="field-error">
              {errors.show_phone}
            </p>
          )}
        </fieldset>

        <div className="form-actions form--span">
          <button type="submit" className="btn btn--primary" disabled={saving}>
            {saving ? "Saving…" : "Save profile"}
          </button>
          <Link to={`/directory/${initial.user_id}`} className="btn btn--secondary">
            Cancel
          </Link>
        </div>
      </form>
    </>
  );
}
