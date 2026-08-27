/**
 * The tokens the mock login has minted, and who each one belongs to.
 *
 * One map, shared, rather than one identity mechanism per handler module.
 * `handlers-parent.ts` used to recognise a caller by finding their user id
 * inside the Authorization header, which meant a token `POST /auth/logout` had
 * already revoked still opened every guardian route — signing out worked in
 * half the mock API and did nothing in the other half.
 *
 * It lives here and not in `handlers.ts` because that module imports
 * `handlers-parent.ts` to register the guardian routes ahead of the clinical
 * ones. Importing back would close the cycle, and `parentHandlers` would be
 * uninitialised at the moment `handlers.ts` spreads it.
 */
import { USERS } from './fixtures/dataset';

/** A row from the demo account list, password and all. */
export type MockUser = (typeof USERS)[number];

/** Tokens minted by the mock login, mapped back to the user's email. */
export const SESSIONS = new Map<string, string>();

/**
 * Resolve the caller from the Authorization header.
 *
 * @param request - the incoming request.
 * @returns The signed-in user, or null if the header is missing, malformed, or
 *   names a token that was never minted or has since been revoked.
 */
export function currentUser(request: Request): MockUser | null {
  const header = request.headers.get('authorization');
  if (header?.startsWith('Bearer ') !== true) return null;
  const email = SESSIONS.get(header.slice('Bearer '.length));
  if (email === undefined) return null;
  return USERS.find((user) => user.email === email) ?? null;
}
