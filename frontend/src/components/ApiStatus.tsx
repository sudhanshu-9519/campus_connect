import type { Health } from "../api/types";
import { useApi } from "../api/useApi";
import { StatusMessage } from "./StatusMessage";

/** Shows whether the backend API (and its database) is reachable. */
export function ApiStatus() {
  const { data, error, loading, reload } = useApi<Health>("/health");

  if (loading) return <StatusMessage kind="loading" title="Checking connection to the server…" />;

  if (error) {
    return (
      <StatusMessage kind="error" title="Server unavailable" onRetry={reload}>
        {error.message}
      </StatusMessage>
    );
  }

  const ok = data?.status === "ok";
  return (
    <div className={`pill ${ok ? "pill--ok" : "pill--warn"}`} role="status">
      <span className="pill__dot" aria-hidden="true" />
      {ok ? "Server connected" : "Server reachable, database unavailable"}
      <span className="pill__meta">API v{data?.version}</span>
    </div>
  );
}
