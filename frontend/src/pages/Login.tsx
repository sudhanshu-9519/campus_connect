import { BookOpen, GraduationCap, LogIn, Megaphone, ShieldCheck, TriangleAlert } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { ApiError } from "../api/client";
import { useAuth } from "../auth/AuthContext";

const DEMO_ACCOUNTS = [
  ["Admin", "admin@campus.local", "Admin@1234"],
  ["Faculty (B.Tech CSE)", "faculty.cse@campus.local", "Faculty@1234"],
  ["Student (B.Tech CSE, Sem 3)", "student.cse@campus.local", "Student@1234"],
  ["Student (BCA, Sem 1)", "student.bca@campus.local", "Student@1234"],
];

const FEATURES = [
  { icon: BookOpen, text: "Papers, notes, syllabi and datesheets for exactly your course and semester." },
  { icon: Megaphone, text: "Announcements from faculty and administration, as soon as they're posted." },
  { icon: ShieldCheck, text: "Private by design: everyone sees only what's meant for them." },
];

export function Login() {
  const { status, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const from = (location.state as { from?: string } | null)?.from ?? "/";

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fieldErrors, setFieldErrors] = useState<{ email?: string; password?: string }>({});
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  if (status === "authenticated") return <Navigate to={from} replace />;

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    const errs: typeof fieldErrors = {};
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email.trim())) errs.email = "Enter your email address.";
    if (!password) errs.password = "Enter your password.";
    setFieldErrors(errs);
    if (Object.keys(errs).length) return;

    setSubmitting(true);
    setError(null);
    try {
      await login(email.trim(), password);
      navigate(from, { replace: true });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Something went wrong. Please try again.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="auth-page">
      <section className="auth-brand" aria-label="About Campus Connection">
        <div className="auth-brand__logo">
          <span className="logo" aria-hidden="true">
            <GraduationCap size={22} />
          </span>
          Campus Connection
        </div>
        <div>
          <h2>Your whole campus, in one place.</h2>
          <p>One home for students, faculty and administrators — built around your program, branch and semester.</p>
          <ul className="auth-features">
            {FEATURES.map(({ icon: Icon, text }) => (
              <li key={text}>
                <Icon size={20} aria-hidden="true" />
                <span>{text}</span>
              </li>
            ))}
          </ul>
        </div>
        <p className="auth-brand__foot">Campus Connection · for students, faculty and administrators</p>
      </section>

      <main className="auth-main">
        <div className="auth-card">
          <div className="brand--mobile">
            <span className="logo" aria-hidden="true">
              <GraduationCap size={20} />
            </span>
            Campus Connection
          </div>
          <h1>Sign in</h1>
          <p className="auth-card__lead">Welcome back! Use your college email to continue.</p>

          {error && (
            <div className="status status--error" role="alert">
              <span className="status__icon" aria-hidden="true">
                <TriangleAlert size={20} />
              </span>
              <p className="status__title">{error}</p>
            </div>
          )}

          <form onSubmit={onSubmit} noValidate className="form">
            <div className="field">
              <label htmlFor="email">Email</label>
              <input
                id="email"
                type="email"
                autoComplete="username"
                placeholder="you@college.edu"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                aria-invalid={!!fieldErrors.email}
                aria-describedby={fieldErrors.email ? "email-error" : undefined}
                autoFocus
              />
              {fieldErrors.email && (
                <p id="email-error" className="field-error">
                  {fieldErrors.email}
                </p>
              )}
            </div>
            <div className="field">
              <label htmlFor="password">Password</label>
              <input
                id="password"
                type="password"
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                aria-invalid={!!fieldErrors.password}
                aria-describedby={fieldErrors.password ? "password-error" : undefined}
              />
              {fieldErrors.password && (
                <p id="password-error" className="field-error">
                  {fieldErrors.password}
                </p>
              )}
            </div>
            <button type="submit" className="btn btn--primary btn--block" disabled={submitting}>
              <LogIn size={17} aria-hidden="true" />
              {submitting ? "Signing in…" : "Sign in"}
            </button>
          </form>

          {import.meta.env.DEV && (
            <details className="demo-accounts">
              <summary>Demo accounts (local development only)</summary>
              <ul>
                {DEMO_ACCOUNTS.map(([label, demoEmail, demoPassword]) => (
                  <li key={demoEmail}>
                    <button
                      type="button"
                      className="link-button"
                      onClick={() => {
                        setEmail(demoEmail);
                        setPassword(demoPassword);
                      }}
                    >
                      {label}
                    </button>
                    <span className="muted small">{demoEmail}</span>
                  </li>
                ))}
              </ul>
            </details>
          )}
        </div>
      </main>
    </div>
  );
}
