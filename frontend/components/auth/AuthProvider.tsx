"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import { api, ApiError, UNAUTHENTICATED_EVENT, type AuthUser } from "@/lib/api";
import { clearVisitorKey } from "@/lib/visitorKey";

type Status = "loading" | "signed-in" | "signed-out" | "unreachable";

interface AuthState {
  status: Status;
  user: AuthUser | null;
  /** True after the person pressed Sign out, so guards don't bounce them to /login. */
  signedOutByUser: boolean;
  signIn: (email: string, password: string) => Promise<AuthUser>;
  signUp: (name: string, email: string, password: string) => Promise<AuthUser>;
  signOut: () => Promise<void>;
  /** Ask the API again, e.g. after the backend comes back up. */
  refresh: () => Promise<void>;
}

const AuthContext = createContext<AuthState | null>(null);

/**
 * Who is signed in, for every screen.
 *
 * The session itself is an HttpOnly cookie owned by the API, so this keeps
 * only the account's public details and never sees the token. Uploads and
 * analyses are stored server-side against the account, which is what makes
 * them follow the person to any browser they sign in from.
 */
export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<Status>("loading");
  const [user, setUser] = useState<AuthUser | null>(null);
  const [signedOutByUser, setSignedOutByUser] = useState(false);

  const refresh = useCallback(async () => {
    try {
      const me = await api.me();
      setUser(me);
      setStatus("signed-in");
    } catch (error) {
      setUser(null);
      // A backend that is down is not the same as being signed out: keep the
      // visitor where they are and let the screen say the API is unreachable.
      setStatus(error instanceof ApiError && error.isNetworkError ? "unreachable" : "signed-out");
    }
  }, []);

  useEffect(() => {
    // Initial session check against the API, an external system.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void refresh();
    const onUnauthenticated = () => {
      setUser(null);
      setSignedOutByUser(false);
      setStatus("signed-out");
    };
    window.addEventListener(UNAUTHENTICATED_EVENT, onUnauthenticated);
    return () => window.removeEventListener(UNAUTHENTICATED_EVENT, onUnauthenticated);
  }, [refresh]);

  const signIn = useCallback(async (email: string, password: string) => {
    const me = await api.signIn(email, password);
    setSignedOutByUser(false);
    setUser(me);
    setStatus("signed-in");
    return me;
  }, []);

  const signUp = useCallback(async (name: string, email: string, password: string) => {
    const me = await api.signUp(name, email, password);
    setSignedOutByUser(false);
    setUser(me);
    setStatus("signed-in");
    return me;
  }, []);

  const signOut = useCallback(async () => {
    try {
      await api.signOut();
    } finally {
      // The visitor's own AI key lives in this browser, not the account, so
      // it goes too: the next person on this machine should not spend it.
      clearVisitorKey();
      setUser(null);
      setSignedOutByUser(true);
      setStatus("signed-out");
    }
  }, []);

  const value = useMemo(
    () => ({ status, user, signedOutByUser, signIn, signUp, signOut, refresh }),
    [status, user, signedOutByUser, signIn, signUp, signOut, refresh],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>.");
  return ctx;
}

/** Only same-site paths, so `?next=` can never send someone off-site. */
export function safeNext(next: string | null | undefined): string {
  if (!next || !next.startsWith("/") || next.startsWith("//") || next.startsWith("/\\")) {
    return "/dashboard";
  }
  return next;
}
