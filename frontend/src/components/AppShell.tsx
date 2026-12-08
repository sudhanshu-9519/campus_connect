import {
  Building2,
  Contact,
  GraduationCap,
  LayoutDashboard,
  Library,
  LogOut,
  Megaphone,
  Menu,
  Moon,
  Settings,
  Sun,
  Users,
  X,
  type LucideIcon,
} from "lucide-react";
import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import type { Role } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { ROLE_LABELS } from "../auth/format";
import { useTheme } from "../theme/ThemeContext";
import { ErrorBoundary } from "./ErrorBoundary";
import { Avatar } from "./ui";

interface NavItem {
  to: string;
  label: string;
  icon: LucideIcon;
  end?: boolean;
  roles?: Role[]; // omitted = everyone
}

// Hiding links is a convenience. The API enforces every permission.
const NAV_SECTIONS: { heading: string; items: NavItem[] }[] = [
  {
    heading: "Overview",
    items: [{ to: "/", label: "Dashboard", icon: LayoutDashboard, end: true }],
  },
  {
    heading: "Learning",
    items: [
      { to: "/library", label: "Document library", icon: Library },
      { to: "/announcements", label: "Announcements", icon: Megaphone },
    ],
  },
  {
    heading: "Campus",
    items: [{ to: "/directory", label: "Faculty directory", icon: Contact }],
  },
  {
    heading: "Administration",
    items: [
      { to: "/admin/users", label: "Users", icon: Users, roles: ["admin"] },
      { to: "/academics", label: "Academic structure", icon: Building2, roles: ["admin", "faculty"] },
    ],
  },
  {
    heading: "Account",
    items: [{ to: "/profile", label: "Profile & settings", icon: Settings }],
  },
];

export function AppShell() {
  const [menuOpen, setMenuOpen] = useState(false);
  const location = useLocation();
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const { resolved, setChoice } = useTheme();

  // Close the mobile drawer after navigating, and on Escape.
  useEffect(() => setMenuOpen(false), [location.pathname]);
  useEffect(() => {
    if (!menuOpen) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setMenuOpen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [menuOpen]);

  const sections = NAV_SECTIONS.map((s) => ({
    ...s,
    items: s.items.filter((i) => !i.roles || (user && i.roles.includes(user.role))),
  })).filter((s) => s.items.length > 0);

  async function onSignOut() {
    await logout();
    navigate("/login", { replace: true });
  }

  const nextTheme = resolved === "dark" ? "light" : "dark";

  return (
    <div className="shell">
      <a className="skip-link" href="#main">
        Skip to main content
      </a>

      <aside id="primary-nav" className={`sidebar ${menuOpen ? "sidebar--open" : ""}`}>
        <Link to="/" className="sidebar__brand">
          <span className="logo" aria-hidden="true">
            <GraduationCap size={21} />
          </span>
          <span>
            <strong>Campus Connection</strong>
            <small>College portal</small>
          </span>
        </Link>

        <nav className="sidebar__nav" aria-label="Primary">
          {sections.map((s) => (
            <div key={s.heading} className="sidebar__section">
              <p className="sidebar__heading">{s.heading}</p>
              <ul>
                {s.items.map((item) => (
                  <li key={item.to}>
                    <NavLink to={item.to} end={item.end} className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
                      <item.icon size={18} aria-hidden="true" />
                      {item.label}
                    </NavLink>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </nav>

        {user && (
          <div className="sidebar__user">
            <Avatar name={user.full_name} />
            <span className="sidebar__user-text">
              <span className="sidebar__user-name">{user.full_name}</span>
              <span className="sidebar__user-role">{ROLE_LABELS[user.role]}</span>
            </span>
            <button type="button" className="icon-btn" onClick={onSignOut} aria-label="Sign out" title="Sign out">
              <LogOut size={17} aria-hidden="true" />
            </button>
          </div>
        )}
      </aside>
      <div className={`sidebar-backdrop ${menuOpen ? "is-visible" : ""}`} aria-hidden="true" onClick={() => setMenuOpen(false)} />

      <div className="main-col">
        <header className="topbar">
          <button
            type="button"
            className="icon-btn menu-toggle"
            aria-expanded={menuOpen}
            aria-controls="primary-nav"
            onClick={() => setMenuOpen((o) => !o)}
          >
            {menuOpen ? <X size={19} aria-hidden="true" /> : <Menu size={19} aria-hidden="true" />}
            <span className="visually-hidden">{menuOpen ? "Close menu" : "Open menu"}</span>
          </button>
          <Link to="/" className="topbar__brand">
            <span className="logo" aria-hidden="true">
              <GraduationCap size={18} />
            </span>
            Campus Connection
          </Link>
          <span className="topbar__spacer" />
          <button
            type="button"
            className="icon-btn"
            onClick={() => setChoice(nextTheme)}
            aria-label={`Switch to ${nextTheme} theme`}
            title={`Switch to ${nextTheme} theme`}
          >
            {resolved === "dark" ? <Sun size={18} aria-hidden="true" /> : <Moon size={18} aria-hidden="true" />}
          </button>
          {user && (
            <Link to="/profile" className="topbar__user" aria-label={`Your profile: ${user.full_name}`}>
              <Avatar name={user.full_name} size="sm" />
              <span className="topbar__user-name">{user.full_name}</span>
            </Link>
          )}
        </header>

        <main id="main" className="content" tabIndex={-1}>
          <ErrorBoundary resetKey={location.pathname}>
            <Outlet />
          </ErrorBoundary>
        </main>
      </div>
    </div>
  );
}
