import { CalendarClock, Clock, Globe, Pencil, UsersRound } from "lucide-react";
import { Link } from "react-router-dom";
import type { Announcement } from "../../api/types";
import { Avatar } from "../../components/ui";
import { formatAnnouncementAudience, formatDateTime, STATE_LABELS } from "./format";

interface Props {
  a: Announcement;
  headingLevel?: "h2" | "h3";
  showState?: boolean;
  compact?: boolean;
}

export function AnnouncementCard({ a, headingLevel = "h2", showState = false, compact = false }: Props) {
  const Heading = headingLevel;
  const when = a.publish_at ?? a.created_at;
  const AudienceIcon = a.program ? UsersRound : Globe;
  return (
    <article className={`card announcement ${compact ? "announcement--compact" : ""}`} aria-labelledby={`ann-${a.id}`}>
      <div className="announcement__head">
        <Heading id={`ann-${a.id}`} className="announcement__title">
          {a.title}
        </Heading>
        {showState && <span className={`tag tag--state tag--${a.state}`}>{STATE_LABELS[a.state]}</span>}
      </div>
      <div className="announcement__meta">
        <span className="tag">
          <AudienceIcon size={13} aria-hidden="true" />
          {formatAnnouncementAudience(a)}
        </span>
        <span>
          <Avatar name={a.author.full_name} size="sm" />
          {a.author.full_name}
        </span>
        <span>
          {a.state === "scheduled" ? <CalendarClock size={14} aria-hidden="true" /> : <Clock size={14} aria-hidden="true" />}
          {a.state === "scheduled" ? "Goes live " : ""}
          <time dateTime={when}>{formatDateTime(when)}</time>
        </span>
        {a.expires_at && (
          <span>
            {a.state === "expired" ? "Expired" : "Until"} <time dateTime={a.expires_at}>{formatDateTime(a.expires_at)}</time>
          </span>
        )}
      </div>
      {/* Plain text only: React escapes it, and pre-wrap keeps the author's line breaks. */}
      <p className={`announcement__body ${compact ? "clamp" : ""}`}>{a.body}</p>
      {a.can_manage && (
        <p className="announcement__actions">
          <Link to={`/announcements/${a.id}/edit`} aria-label={`Edit ${a.title}`}>
            <Pencil size={14} aria-hidden="true" />
            Edit
          </Link>
        </p>
      )}
    </article>
  );
}
