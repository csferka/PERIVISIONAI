// Token storage, one namespace per role so the doctor dashboard and the mother app can be
// signed in side by side on one machine (rehearsals). localStorage is acceptable for the
// hackathon build; production would move the refresh token to an httpOnly cookie.

import type { TokenPair } from "./types";

export type Audience = "doctor" | "mother";

const KEYS: Record<Audience, { access: string; refresh: string }> = {
  doctor: { access: "pzm.access", refresh: "pzm.refresh" },
  mother: { access: "pzm.m.access", refresh: "pzm.m.refresh" },
};

function storage(): Storage | null {
  try {
    return typeof window === "undefined" ? null : window.localStorage;
  } catch {
    return null; // private mode / blocked storage
  }
}

export function getAccessToken(audience: Audience = "doctor"): string | null {
  return storage()?.getItem(KEYS[audience].access) ?? null;
}

export function getRefreshToken(audience: Audience = "doctor"): string | null {
  return storage()?.getItem(KEYS[audience].refresh) ?? null;
}

export function saveTokens(tokens: TokenPair, audience: Audience = "doctor"): void {
  const s = storage();
  s?.setItem(KEYS[audience].access, tokens.access_token);
  s?.setItem(KEYS[audience].refresh, tokens.refresh_token);
}

export function clearTokens(audience: Audience = "doctor"): void {
  const s = storage();
  s?.removeItem(KEYS[audience].access);
  s?.removeItem(KEYS[audience].refresh);
}

export function isLoggedIn(audience: Audience = "doctor"): boolean {
  return getAccessToken(audience) !== null;
}
