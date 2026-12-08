import { Clock, Mail, MapPin, Pencil, Phone } from "lucide-react";
import { Link, useLocation, useParams } from "react-router-dom";
import type { FacultyCard } from "../../api/types";
import { useApi } from "../../api/useApi";
import { useAuth } from "../../auth/AuthContext";
import { formatAssignment } from "../../auth/format";
import { StatusMessage } from "../../components/StatusMessage";
import { Avatar, BackLink } from "../../components/ui";

export function FacultyDetail() {
  const { id } = useParams();
  const { user } = useAuth();
  const flash = (useLocation().state as { message?: string } | null)?.message;
  const { data: f, error, loading, reload } = useApi<FacultyCard>(`/directory/faculty/${id}`);

  if (loading && !f) return <StatusMessage kind="loading" title="Loading profile…" />;
  if (error?.status === 404)
    return (
      <StatusMessage kind="error" title="Faculty member not found">
        They may have left or the link is wrong. <Link to="/directory">Back to the directory</Link>
      </StatusMessage>
    );
  if (error || !f)
    return (
      <StatusMessage kind="error" title="Couldn't load this profile" onRetry={reload}>
        {error?.message}
      </StatusMessage>
    );

  const canEdit = user?.role === "admin" || user?.id === f.id;

  return (
    <>
      <BackLink to="/directory">Back to the directory</BackLink>
      {flash && (
        <p className="form-success" role="status">
          {flash}
        </p>
      )}
      <section className="card profile-hero" aria-labelledby="faculty-name">
        <Avatar name={f.full_name} size="lg" />
        <div className="faculty-card__who">
          <h1 id="faculty-name">{f.full_name}</h1>
          <div className="profile-hero__meta">
            {f.designation && <span>{f.designation}</span>}
            {f.department && <span className="muted">· {f.department}</span>}
          </div>
        </div>
        {canEdit && (
          <Link to={`/directory/${f.id}/edit`} className="btn btn--secondary profile-hero__action">
            <Pencil size={16} aria-hidden="true" />
            Edit profile
          </Link>
        )}
      </section>

      <div className="card-grid card-grid--wide">
        <section className="card" aria-labelledby="contact-heading">
          <h2 id="contact-heading">Contact</h2>
          <ul className="contact-list">
            <li>
              <Mail size={16} aria-hidden="true" />
              <a href={`mailto:${f.email}`}>{f.email}</a>
            </li>
            {f.phone && (
              <li>
                <Phone size={16} aria-hidden="true" />
                <a href={`tel:${f.phone.replace(/[^\d+]/g, "")}`}>{f.phone}</a>
              </li>
            )}
            <li>
              <MapPin size={16} aria-hidden="true" />
              <span>{f.office_location ?? <span className="muted">Office not listed</span>}</span>
            </li>
            <li>
              <Clock size={16} aria-hidden="true" />
              <span>{f.office_hours ?? <span className="muted">Office hours not listed</span>}</span>
            </li>
          </ul>
        </section>

        <section className="card" aria-labelledby="teaching-heading">
          <h2 id="teaching-heading">Teaches</h2>
          {f.teaches.length === 0 ? (
            <p className="muted">No teaching assignments listed.</p>
          ) : (
            <ul className="chip-list">
              {f.teaches.map((t) => (
                <li key={formatAssignment(t)} className="chip">
                  {formatAssignment(t)}
                </li>
              ))}
            </ul>
          )}
        </section>

        {f.bio && (
          <section className="card" aria-labelledby="about-heading">
            <h2 id="about-heading">About</h2>
            <p className="announcement__body">{f.bio}</p>
          </section>
        )}
      </div>
    </>
  );
}
