import { Inbox, RefreshCw, TriangleAlert, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

interface Props {
  kind: "loading" | "error" | "empty";
  title: string;
  children?: ReactNode;
  onRetry?: () => void;
  icon?: LucideIcon;
}

/** Consistent loading / error / empty state block. */
export function StatusMessage({ kind, title, children, onRetry, icon }: Props) {
  const Icon = icon ?? (kind === "error" ? TriangleAlert : Inbox);
  return (
    <div
      className={`status status--${kind}`}
      role={kind === "error" ? "alert" : "status"}
      aria-live={kind === "error" ? "assertive" : "polite"}
    >
      {kind === "loading" ? (
        <span className="spinner" aria-hidden="true" />
      ) : (
        <span className="status__icon" aria-hidden="true">
          <Icon size={kind === "empty" ? 22 : 20} />
        </span>
      )}
      <div>
        <p className="status__title">{title}</p>
        {children && <div className="status__body">{children}</div>}
        {onRetry && (
          <button type="button" className="btn btn--secondary btn--small" onClick={onRetry}>
            <RefreshCw size={15} aria-hidden="true" />
            Try again
          </button>
        )}
      </div>
    </div>
  );
}
