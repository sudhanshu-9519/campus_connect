import type { ReactNode } from "react";
import { Navigate, Outlet, useLocation } from "react-router-dom";
import type { Role } from "../api/types";
import { StatusMessage } from "../components/StatusMessage";
import { useAuth } from "./AuthContext";

/** Redirects to /login when signed out. UI convenience only – the API enforces access. */
export function RequireAuth() {
  const { status, error, retry } = useAuth();
  const location = useLocation();

  if (status === "loading") {
    return (
      <div className="centered-page">
        <StatusMessage kind="loading" title="Loading Campus Connection…" />
      </div>
    );
  }
  if (status === "error") {
    return (
      <div className="centered-page">
        <StatusMessage kind="error" title="Server unavailable" onRetry={retry}>
          {error?.message}
        </StatusMessage>
      </div>
    );
  }
  if (status === "anonymous") {
    return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  }
  return <Outlet />;
}

/** Shows a "no access" message for roles that shouldn't see a page. */
export function RequireRole({ roles, children }: { roles: Role[]; children: ReactNode }) {
  const { user } = useAuth();
  if (!user || !roles.includes(user.role)) {
    return (
      <StatusMessage kind="error" title="You don't have access to this page">
        This page is only available to {roles.join(" and ")} accounts.
      </StatusMessage>
    );
  }
  return <>{children}</>;
}
