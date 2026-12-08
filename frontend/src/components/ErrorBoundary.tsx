import { Component, type ErrorInfo, type ReactNode } from "react";

interface State {
  error: Error | null;
}

/**
 * Catches rendering errors so a bug in one page shows a recovery message
 * instead of a blank screen. Resets when the user navigates (``resetKey``).
 */
export class ErrorBoundary extends Component<{ children: ReactNode; resetKey?: string }, State> {
  state: State = { error: null };

  static getDerivedStateFromError(error: Error): State {
    return { error };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("Unexpected UI error", error, info.componentStack);
  }

  componentDidUpdate(prev: { resetKey?: string }) {
    if (this.state.error && prev.resetKey !== this.props.resetKey) this.setState({ error: null });
  }

  render() {
    if (!this.state.error) return this.props.children;
    return (
      <div className="status status--error" role="alert">
        <div>
          <p className="status__title">Something went wrong on this page.</p>
          <p className="status__body">Try again, or go back to the dashboard. If it keeps happening, please tell an administrator.</p>
          <div className="form-actions">
            <button type="button" className="btn btn--secondary" onClick={() => this.setState({ error: null })}>
              Try again
            </button>
            <a className="btn btn--secondary" href="/">
              Go to the dashboard
            </a>
          </div>
        </div>
      </div>
    );
  }
}
