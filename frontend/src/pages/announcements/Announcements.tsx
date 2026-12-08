import { CircleCheck, Inbox, Megaphone, Plus, SlidersHorizontal } from "lucide-react";
import { useState } from "react";
import { Link, useLocation, useSearchParams } from "react-router-dom";
import { PageHeader } from "../../components/ui";
import type { AnnouncementList, AnnouncementState } from "../../api/types";
import { useApi } from "../../api/useApi";
import { useAuth } from "../../auth/AuthContext";
import { StatusMessage } from "../../components/StatusMessage";
import { AnnouncementCard } from "./AnnouncementCard";
import { STATE_LABELS } from "./format";

const PAGE = 20;

export function Announcements() {
  const { user } = useAuth();
  const isStaff = user?.role === "admin" || user?.role === "faculty";
  const [params, setParams] = useSearchParams();
  const manage = isStaff && params.get("view") === "manage";
  const flash = (useLocation().state as { message?: string } | null)?.message;

  return (
    <>
      <PageHeader
        icon={Megaphone}
        title="Announcements"
        description={manage ? "Drafts, scheduled, live and past announcements you can manage." : "Notices for you from faculty and administration."}
        actions={
          isStaff && (
            <Link to="/announcements/new" className="btn btn--primary">
              <Plus size={17} aria-hidden="true" />
              New announcement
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

      {isStaff && (
        <nav className="tabs" aria-label="Announcement views">
          <Link to="/announcements" className="tab" aria-current={!manage ? "page" : undefined}>
            <Inbox size={16} aria-hidden="true" />
            Feed
          </Link>
          <Link to="/announcements?view=manage" className="tab" aria-current={manage ? "page" : undefined}>
            <SlidersHorizontal size={16} aria-hidden="true" />
            Manage
          </Link>
        </nav>
      )}

      {manage ? <ManageList state={params.get("state") ?? ""} onState={(s) => setParams(s ? { view: "manage", state: s } : { view: "manage" }, { replace: true })} /> : <Feed />}
    </>
  );
}

function Feed() {
  const [limit, setLimit] = useState(PAGE);
  const { data, error, loading, reload } = useApi<AnnouncementList>(`/announcements?limit=${limit}`);

  if (loading && !data) return <StatusMessage kind="loading" title="Loading announcements…" />;
  if (error)
    return (
      <StatusMessage kind="error" title="Couldn't load announcements" onRetry={reload}>
        {error.message}
      </StatusMessage>
    );
  if (!data || data.items.length === 0)
    return <StatusMessage kind="empty" title="No announcements right now">New notices for your program will appear here.</StatusMessage>;

  return (
    <section aria-label="Announcement feed">
      <div className="stack">
        {data.items.map((a) => (
          <AnnouncementCard key={a.id} a={a} />
        ))}
      </div>
      {data.total > data.items.length && (
        <p className="center">
          <button type="button" className="btn btn--secondary" onClick={() => setLimit((l) => l + PAGE)} disabled={loading}>
            {loading ? "Loading…" : "Show more"}
          </button>
        </p>
      )}
    </section>
  );
}

function ManageList({ state, onState }: { state: string; onState: (s: string) => void }) {
  const { data, error, loading, reload } = useApi<AnnouncementList>(`/announcements/manage?limit=100${state ? `&state=${state}` : ""}`);

  return (
    <section aria-label="Manage announcements">
      <div className="filters">
        <div className="field">
          <label htmlFor="ann-state">Show</label>
          <select id="ann-state" value={state} onChange={(e) => onState(e.target.value)}>
            <option value="">All</option>
            {(Object.keys(STATE_LABELS) as AnnouncementState[]).map((s) => (
              <option key={s} value={s}>
                {STATE_LABELS[s]}
              </option>
            ))}
          </select>
        </div>
      </div>
      {loading && !data && <StatusMessage kind="loading" title="Loading…" />}
      {error && (
        <StatusMessage kind="error" title="Couldn't load announcements" onRetry={reload}>
          {error.message}
        </StatusMessage>
      )}
      {data && data.items.length === 0 && <StatusMessage kind="empty" title="Nothing here yet" />}
      {data && data.items.length > 0 && (
        <div className="stack">
          {data.items.map((a) => (
            <AnnouncementCard key={a.id} a={a} showState compact />
          ))}
        </div>
      )}
    </section>
  );
}
