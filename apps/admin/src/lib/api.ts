const API_BASE = (process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8011").replace(/\/$/, "");
const STORAGE_KEY = "concierge_admin_api_key";

export function getStoredAdminKey(): string {
  if (typeof window === "undefined") {
    return process.env.NEXT_PUBLIC_ADMIN_API_KEY || "";
  }
  return window.sessionStorage.getItem(STORAGE_KEY) || process.env.NEXT_PUBLIC_ADMIN_API_KEY || "";
}

export function setStoredAdminKey(key: string): void {
  if (typeof window !== "undefined") {
    window.sessionStorage.setItem(STORAGE_KEY, key.trim());
  }
}

export function clearStoredAdminKey(): void {
  if (typeof window !== "undefined") {
    window.sessionStorage.removeItem(STORAGE_KEY);
  }
}

export async function adminFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const adminKey = getStoredAdminKey();
  const headers = new Headers(init?.headers);
  headers.set("Content-Type", "application/json");
  if (adminKey) {
    headers.set("X-Admin-Key", adminKey);
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers,
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Admin API error ${res.status}`);
  }
  return (await res.json()) as T;
}
