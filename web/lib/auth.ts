// Token storage for the dashboard. localStorage is acceptable for the hackathon build;
// production would move the refresh token to an httpOnly cookie.

import type { TokenPair } from "./types";

const ACCESS = "pzm.access";
const REFRESH = "pzm.refresh";

function storage(): Storage | null {
  try {
    return typeof window === "undefined" ? null : window.localStorage;
  } catch {
    return null; // private mode / blocked storage
  }
}

export function getAccessToken(): string | null {
  return storage()?.getItem(ACCESS) ?? null;
}

export function getRefreshToken(): string | null {
  return storage()?.getItem(REFRESH) ?? null;
}

export function saveTokens(tokens: TokenPair): void {
  const s = storage();
  s?.setItem(ACCESS, tokens.access_token);
  s?.setItem(REFRESH, tokens.refresh_token);
}

export function clearTokens(): void {
  const s = storage();
  s?.removeItem(ACCESS);
  s?.removeItem(REFRESH);
}

export function isLoggedIn(): boolean {
  return getAccessToken() !== null;
}
