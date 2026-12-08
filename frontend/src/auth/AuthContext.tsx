import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { apiGet, apiPost, ApiError, setUnauthorizedHandler } from "../api/client";
import type { User } from "../api/types";

type Status = "loading" | "authenticated" | "anonymous" | "error";

interface AuthValue {
  status: Status;
  user: User | null;
  error: ApiError | null;
  login: (email: string, password: string) => Promise<User>;
  logout: () => Promise<void>;
  setUser: (u: User) => void;
  retry: () => void;
}

const AuthContext = createContext<AuthValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUserState] = useState<User | null>(null);
  const [status, setStatus] = useState<Status>("loading");
  const [error, setError] = useState<ApiError | null>(null);
  const [attempt, setAttempt] = useState(0);

  // Ask the server who we are. The session cookie is HttpOnly, so the server is
  // the only source of truth for whether we're signed in.
  useEffect(() => {
    let cancelled = false;
    setStatus("loading");
    apiGet<User>("/auth/me")
      .then((u) => {
        if (cancelled) return;
        setUserState(u);
        setStatus("authenticated");
      })
      .catch((e: unknown) => {
        if (cancelled) return;
        setUserState(null);
        if (e instanceof ApiError && e.status === 401) {
          setStatus("anonymous");
        } else {
          setError(e instanceof ApiError ? e : new ApiError(String(e), null));
          setStatus("error");
        }
      });
    return () => {
      cancelled = true;
    };
  }, [attempt]);

  useEffect(() => {
    setUnauthorizedHandler(() => {
      setUserState(null);
      setStatus("anonymous");
    });
    return () => setUnauthorizedHandler(null);
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const u = await apiPost<User>("/auth/login", { email, password });
    setUserState(u);
    setError(null);
    setStatus("authenticated");
    return u;
  }, []);

  const logout = useCallback(async () => {
    try {
      await apiPost("/auth/logout");
    } finally {
      setUserState(null);
      setStatus("anonymous");
    }
  }, []);

  const setUser = useCallback((u: User) => setUserState(u), []);
  const retry = useCallback(() => setAttempt((n) => n + 1), []);

  const value = useMemo(
    () => ({ status, user, error, login, logout, setUser, retry }),
    [status, user, error, login, logout, setUser, retry],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}
