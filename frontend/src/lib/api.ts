import { useEffect, useState } from "react";

export const API_BASE =
  typeof window !== "undefined" && process.env.NEXT_PUBLIC_API_URL !== undefined
    ? process.env.NEXT_PUBLIC_API_URL
    : process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8010";

export function useHasToken(): boolean {
  const [hasToken, setHasToken] = useState(false);
  useEffect(() => {
    setHasToken(Boolean(getToken()));
  }, []);
  return hasToken;
}

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("cp_token");
}

export function setAuthSession(token: string, workspaceId?: string) {
  if (typeof window === "undefined") return;
  localStorage.setItem("cp_token", token);
  if (workspaceId) localStorage.setItem("cp_workspace_id", workspaceId);
}

export function clearAuthSession() {
  if (typeof window === "undefined") return;
  localStorage.removeItem("cp_last_job_id");
  localStorage.removeItem("cp_last_article_id");
  localStorage.removeItem("cp_token");
  localStorage.removeItem("cp_workspace_id");
}

export function getWorkspaceId(): string {
  if (typeof window === "undefined") return "";
  return localStorage.getItem("cp_workspace_id") || "";
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (res.status === 401 && token && token === getToken()) {
    clearAuthSession();
  }

  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || `Request failed (${res.status})`);
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}
