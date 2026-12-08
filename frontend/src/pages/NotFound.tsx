import { Compass, LayoutDashboard } from "lucide-react";
import { Link } from "react-router-dom";

export function NotFound() {
  return (
    <div className="status status--empty">
      <span className="status__icon" aria-hidden="true">
        <Compass size={22} />
      </span>
      <h1>Page not found</h1>
      <p className="muted">The page you were looking for doesn't exist or has moved.</p>
      <Link to="/" className="btn btn--primary">
        <LayoutDashboard size={17} aria-hidden="true" />
        Back to the dashboard
      </Link>
    </div>
  );
}
