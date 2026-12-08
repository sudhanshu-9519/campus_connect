import { Clock, Mail, MapPin, Pencil, Phone } from "lucide-react";
import { Link } from "react-router-dom";
import type { FacultyCard as FacultyCardData } from "../../api/types";
import { formatAssignment } from "../../auth/format";
import { Avatar } from "../../components/ui";

interface Props {
  f: FacultyCardData;
  canEdit?: boolean;
}

/** One faculty member in the directory grid. */
export function FacultyCard({ f, canEdit = false }: Props) {
  return (
    <article className="card faculty-card" aria-labelledby={`faculty-${f.id}`}>
      <div className="faculty-card__head">
        <Avatar name={f.full_name} size="lg" />
        <div className="faculty-card__who">
          <h2 id={`faculty-${f.id}`} className="faculty-card__name">
            <Link to={`/directory/${f.id}`}>{f.full_name}</Link>
          </h2>
          {f.designation && <p className="faculty-card__designation">{f.designation}</p>}
          {f.department && <p className="muted small">{f.department}</p>}
        </div>
      </div>

      {f.teaches.length > 0 && (
        <div>
          <p className="faculty-card__label">Teaches</p>
          <ul className="chip-list">
            {f.teaches.map((t) => (
              <li key={formatAssignment(t)} className="chip">
                {formatAssignment(t)}
              </li>
            ))}
          </ul>
        </div>
      )}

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
        {f.office_location && (
          <li>
            <MapPin size={16} aria-hidden="true" />
            <span>
              <span className="visually-hidden">Office: </span>
              {f.office_location}
            </span>
          </li>
        )}
        {f.office_hours && (
          <li>
            <Clock size={16} aria-hidden="true" />
            <span>
              <span className="visually-hidden">Office hours: </span>
              {f.office_hours}
            </span>
          </li>
        )}
      </ul>

      {canEdit && (
        <p className="faculty-card__actions">
          <Link to={`/directory/${f.id}/edit`} aria-label={`Edit directory profile for ${f.full_name}`}>
            <Pencil size={14} aria-hidden="true" />
            Edit profile
          </Link>
        </p>
      )}
    </article>
  );
}
