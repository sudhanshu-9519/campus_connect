import {
  ArrowRight,
  BookOpen,
  Building2,
  Contact,
  Layers,
  Library,
  Megaphone,
  Settings,
  Upload,
  Users,
  type LucideIcon,
} from "lucide-react";
import { Link } from "react-router-dom";
import type { AnnouncementList, DocumentList, DocumentOptions, Role, User, UserList } from "../api/types";
import { useApi } from "../api/useApi";
import { useAuth } from "../auth/AuthContext";
import { formatAssignment } from "../auth/format";
import { ApiStatus } from "../components/ApiStatus";
import { StatusMessage } from "../components/StatusMessage";
import { CategoryTag, FileIcon } from "../components/ui";
import { AnnouncementCard } from "./announcements/AnnouncementCard";
import { formatDate } from "./library/format";

interface QuickAction {
  title: string;
  text: string;
  to: string;
  icon: LucideIcon;
  roles?: Role[];
}

const QUICK_ACTIONS: QuickAction[] = [
  { title: "Document library", text: "Papers, notes, syllabi and datesheets.", to: "/library", icon: Library },
  { title: "Upload a document", text: "Share material with your students.", to: "/library/upload", icon: Upload, roles: ["admin", "faculty"] },
  { title: "Post an announcement", text: "Publish or schedule a notice.", to: "/announcements/new", icon: Megaphone, roles: ["admin", "faculty"] },
  { title: "Faculty directory", text: "Office hours and how to reach faculty.", to: "/directory", icon: Contact },
  { title: "Manage users", text: "Accounts, roles and academic scope.", to: "/admin/users", icon: Users, roles: ["admin"] },
  { title: "Academic structure", text: "Programs, branches and subjects.", to: "/academics", icon: Building2, roles: ["admin", "faculty"] },
  { title: "Profile & settings", text: "Details, password and theme.", to: "/profile", icon: Settings },
];

const compact = new Intl.NumberFormat(undefined, { notation: "compact", maximumFractionDigits: 1 });
const today = new Intl.DateTimeFormat(undefined, { weekday: "long", day: "numeric", month: "long" });

/** Stat tile: label + value (auto-compact). No delta – there's no history to compare against. */
function Stat({ label, value, icon: Icon, to }: { label: string; value: number | string | null; icon: LucideIcon; to: string }) {
  return (
    <Link to={to} className="card card--link stat">
      <span className="stat__icon" aria-hidden="true">
        <Icon size={20} />
      </span>
      <span>
        <span className="stat__label">{label}</span>
        {value === null ? (
          <span className="skeleton" aria-label="Loading" role="img" />
        ) : (
          <span className={`stat__value ${typeof value === "string" ? "stat__value--text" : ""}`}>
            {typeof value === "number" ? compact.format(value) : value}
          </span>
        )}
      </span>
    </Link>
  );
}

function SubjectsStat() {
  const { data } = useApi<DocumentOptions>("/documents/options");
  return <Stat label="Subjects this semester" value={data ? data.subjects.length : null} icon={BookOpen} to="/library" />;
}

function UsersStat() {
  const { data } = useApi<UserList>("/admin/users?active=true&limit=1");
  return <Stat label="Active users" value={data ? data.total : null} icon={Users} to="/admin/users" />;
}

function RoleStat({ user }: { user: User }) {
  if (user.role === "student") return <SubjectsStat />;
  if (user.role === "admin") return <UsersStat />;
  return <Stat label="Teaching assignments" value={user.assignments.length} icon={Layers} to="/profile" />;
}

function scopeTags(user: User): string[] {
  if (user.role === "admin") return ["All programs", "Administrator"];
  if (user.role === "faculty") return user.assignments.length ? user.assignments.map(formatAssignment) : ["No teaching assignments yet"];
  return [user.program?.code, user.branch?.code, user.semester ? `Semester ${user.semester.number}` : null].filter(Boolean) as string[];
}

export function Dashboard() {
  const { user } = useAuth();
  const latest = useApi<AnnouncementList>("/announcements?limit=3");
  const recent = useApi<DocumentList>("/documents?limit=5");
  if (!user) return null;
  const actions = QUICK_ACTIONS.filter((c) => !c.roles || c.roles.includes(user.role));

  return (
    <>
      <section className="hero" aria-labelledby="welcome-heading">
        <div>
          <p className="hero__eyebrow">{today.format(new Date())}</p>
          <h1 id="welcome-heading">Welcome, {user.full_name.split(" ")[0]}</h1>
          <p className="hero__scope">
            <span className="visually-hidden">Your access: </span>
            {scopeTags(user).map((t) => (
              <span key={t} className="tag">
                {t}
              </span>
            ))}
          </p>
        </div>
        <ApiStatus />
      </section>

      <section className="stat-grid" aria-label="At a glance">
        <Stat label="Documents for you" value={recent.data ? recent.data.total : recent.error ? "—" : null} icon={Library} to="/library" />
        <Stat label="Live announcements" value={latest.data ? latest.data.total : latest.error ? "—" : null} icon={Megaphone} to="/announcements" />
        <RoleStat user={user} />
      </section>

      <div className="dash-grid">
        <section className="dashboard-section" aria-labelledby="latest-heading">
          <div className="section-head">
            <h2 id="latest-heading">Latest announcements</h2>
            <Link to="/announcements">
              See all <ArrowRight size={15} aria-hidden="true" />
            </Link>
          </div>
          {latest.loading && !latest.data && <StatusMessage kind="loading" title="Loading announcements…" />}
          {latest.error && (
            <StatusMessage kind="error" title="Couldn't load announcements" onRetry={latest.reload}>
              {latest.error.message}
            </StatusMessage>
          )}
          {latest.data && latest.data.items.length === 0 && <StatusMessage kind="empty" icon={Megaphone} title="No announcements right now" />}
          {latest.data && latest.data.items.length > 0 && (
            <div className="stack">
              {latest.data.items.map((a) => (
                <AnnouncementCard key={a.id} a={a} headingLevel="h3" compact />
              ))}
            </div>
          )}
        </section>

        <section className="dashboard-section" aria-labelledby="recent-heading">
          <div className="section-head">
            <h2 id="recent-heading">Recent documents</h2>
            <Link to="/library">
              Library <ArrowRight size={15} aria-hidden="true" />
            </Link>
          </div>
          {recent.loading && !recent.data && <StatusMessage kind="loading" title="Loading documents…" />}
          {recent.error && (
            <StatusMessage kind="error" title="Couldn't load documents" onRetry={recent.reload}>
              {recent.error.message}
            </StatusMessage>
          )}
          {recent.data && recent.data.items.length === 0 && <StatusMessage kind="empty" icon={Library} title="No documents yet" />}
          {recent.data && recent.data.items.length > 0 && (
            <div className="card card--flush">
              <ul className="mini-list">
                {recent.data.items.map((d) => (
                  <li key={d.id}>
                    <Link to={`/library/${d.id}`} className="mini-item">
                      <FileIcon ext={d.file_ext} small />
                      <span className="mini-item__text">
                        <span className="mini-item__title">{d.title}</span>
                        <span className="mini-item__meta">
                          <CategoryTag category={d.category} /> {formatDate(d.created_at)}
                        </span>
                      </span>
                    </Link>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </section>
      </div>

      <section aria-labelledby="shortcuts-heading">
        <div className="section-head">
          <h2 id="shortcuts-heading">Quick actions</h2>
        </div>
        <div className="quick-grid">
          {actions.map((c) => (
            <Link key={c.to} to={c.to} className="card card--link">
              <span className="icon-tile" aria-hidden="true">
                <c.icon size={20} />
              </span>
              <span>
                <h3>{c.title}</h3>
                <p>{c.text}</p>
              </span>
            </Link>
          ))}
        </div>
      </section>
    </>
  );
}
