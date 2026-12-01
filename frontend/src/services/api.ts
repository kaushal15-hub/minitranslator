export const API_BASE = "http://127.0.0.1:8000/api/v1";
export const WS_BASE = "ws://127.0.0.1:8000/api/v1";

export type UserRole = "teacher" | "student" | "admin";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  preferred_language: string;
  is_active: boolean;
  created_at: string;
}

export interface Domain {
  id: string;
  name: string;
  slug: string;
  description: string | null;
}

export interface Classroom {
  id: string;
  title: string;
  room_code: string;
  host_id: string;
  domain_id: string;
  source_language: string;
  status: "idle" | "live" | "ended";
  summary?: string | null;
  key_terms?: string[] | null;
  created_at: string;
}

export interface ClassroomSummary {
  classroom_id: string;
  status: "idle" | "live" | "ended";
  bullets: string[];
  original_bullets: string[];
  key_terms: string[];
  utterance_count: number;
}

export function getToken(): string | null {
  return localStorage.getItem("access_token");
}

export function setToken(token: string | null): void {
  if (token) {
    localStorage.setItem("access_token", token);
  } else {
    localStorage.removeItem("access_token");
  }
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getToken();
  const headers = new Headers(options.headers || {});

  if (!(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      if (err.detail) {
        detail = typeof err.detail === "string" ? err.detail : JSON.stringify(err.detail);
      }
    } catch {
      // ignore non-JSON error body
    }
    throw new Error(detail);
  }

  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}

export async function getClassroomSummary(
  classroomId: string,
  targetLang?: string
): Promise<ClassroomSummary> {
  const query = targetLang ? `?target_lang=${encodeURIComponent(targetLang)}` : "";
  return apiFetch<ClassroomSummary>(`/classrooms/${classroomId}/summary${query}`);
}