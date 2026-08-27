'use client';

/**
 * Session state and the auth boundary.
 *
 * Sits behind a narrow interface for the same reason the backend's auth does: the
 * build spec puts an `AuthProvider` seam in front of JWT so Keycloak or OIDC can
 * replace it later. Nothing outside this file knows a token exists.
 *
 * Client-side route protection is a **usability** measure, not a security one.
 * The API rejects every unauthenticated and unauthorised request on its own — see
 * the 401/403 paths in the MSW handlers, which mirror what FastAPI will do. A
 * user who bypasses this gets an empty screen and an error, not data.
 */
import { useRouter } from 'next/navigation';
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';

import { ApiError, apiRequest, setAccessToken } from '@/lib/api/client';
import type { CurrentUser, LoginRequest, TokenPair } from '@/lib/api/types';

export type Role = CurrentUser['role'];

interface SessionState {
  user: CurrentUser | null;
  status: 'loading' | 'authenticated' | 'anonymous';
  signIn: (credentials: LoginRequest) => Promise<void>;
  signOut: () => Promise<void>;
}

const SessionContext = createContext<SessionState | null>(null);

/** Reason a sign-in failed, as a message key the UI translates. */
export class SignInError extends Error {
  readonly messageKey: string;

  constructor(messageKey: string) {
    super(messageKey);
    this.name = 'SignInError';
    this.messageKey = messageKey;
  }
}

export function SessionProvider({ children }: { children: React.ReactNode }): React.JSX.Element {
  const [user, setUser] = useState<CurrentUser | null>(null);
  const [status, setStatus] = useState<SessionState['status']>('loading');

  // Restore the session on mount. The token lives in sessionStorage, so a page
  // refresh keeps the user signed in but closing the tab does not.
  useEffect(() => {
    let cancelled = false;

    async function restore(): Promise<void> {
      try {
        const me = await apiRequest<CurrentUser>('/auth/me');
        if (!cancelled) {
          setUser(me);
          setStatus('authenticated');
        }
      } catch {
        if (!cancelled) {
          setUser(null);
          setStatus('anonymous');
        }
      }
    }

    void restore();
    return () => {
      cancelled = true;
    };
  }, []);

  const signIn = useCallback(async (credentials: LoginRequest): Promise<void> => {
    let tokens: TokenPair;
    try {
      tokens = await apiRequest<TokenPair>('/auth/login', {
        method: 'POST',
        body: credentials,
        anonymous: true,
      });
    } catch (error) {
      if (error instanceof ApiError) {
        // The API deliberately returns the same code for an unknown email and a
        // wrong password, so the UI cannot leak which staff accounts exist.
        throw new SignInError(error.status === 403 ? 'ui.auth.inactive' : 'ui.auth.invalid');
      }
      throw error;
    }

    setAccessToken(tokens.access_token);
    const me = await apiRequest<CurrentUser>('/auth/me');
    setUser(me);
    setStatus('authenticated');
  }, []);

  const signOut = useCallback(async (): Promise<void> => {
    try {
      await apiRequest<undefined>('/auth/logout', { method: 'POST' });
    } finally {
      setAccessToken(null);
      setUser(null);
      setStatus('anonymous');
    }
  }, []);

  const value = useMemo<SessionState>(
    () => ({ user, status, signIn, signOut }),
    [user, status, signIn, signOut],
  );

  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

/**
 * Read the current session.
 *
 * @throws if called outside {@link SessionProvider}, which is a wiring bug.
 */
export function useSession(): SessionState {
  const context = useContext(SessionContext);
  if (context === null) {
    throw new Error('useSession must be used inside a SessionProvider');
  }
  return context;
}

/**
 * Redirect to the login page unless signed in.
 *
 * Returns the session so a caller can render a skeleton while it resolves.
 */
export function useRequireSession(): SessionState {
  const session = useSession();
  const router = useRouter();

  useEffect(() => {
    if (session.status === 'anonymous') {
      router.replace('/login');
    }
  }, [session.status, router]);

  return session;
}

/** Whether a role may see clinical data (build spec 2.12). */
export function canSeeClinicalData(role: Role | undefined): boolean {
  return role === 'slp' || role === 'admin' || role === 'researcher';
}

/** Whether a role may administer the system. */
export function isAdmin(role: Role | undefined): boolean {
  return role === 'admin';
}

/**
 * Whether a role may view participant media.
 *
 * Researchers are deliberately excluded: they read pseudonymized aggregate data,
 * and video is identifying however it is stored.
 */
export function canViewMedia(role: Role | undefined): boolean {
  return role === 'slp' || role === 'admin';
}

/**
 * Whether this is a guardian rather than a member of staff.
 *
 * Used to route: a parent has no clinical workspace to land on, and showing
 * them one that answers 403 to every call is worse than not showing it.
 */
export function isParent(role: Role | undefined): boolean {
  return role === 'parent';
}

/**
 * Whether a role may add footage.
 *
 * Mirrors `RECORDING_ROLES` in `backend/lumasense_api/api/deps.py`, which is the
 * authority — this is a usability copy of it, and the two must agree or a parent
 * sees a record button the API refuses. A researcher is absent from both: they
 * read pseudonymized aggregates, and video is identifying however it is stored.
 */
export function canRecord(role: Role | undefined): boolean {
  return role === 'slp' || role === 'admin' || role === 'parent';
}
