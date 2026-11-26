/**
 * API client for interacting with the Codebase Onboarding Crew FastAPI backend.
 */

const API_BASE = typeof window !== "undefined" ? "" : "http://localhost:8000";

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("token");
}

export function setToken(token: string) {
  if (typeof window !== "undefined") {
    localStorage.setItem("token", token);
  }
}

export function clearToken() {
  if (typeof window !== "undefined") {
    localStorage.removeItem("token");
    localStorage.removeItem("user");
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers = new Headers(options.headers || {});
  headers.set("Content-Type", "application/json");
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    let errorDetail = `Request failed with status ${res.status}`;
    try {
      const errJson = await res.json();
      errorDetail = errJson.detail || errorDetail;
    } catch (_) {}
    throw new Error(errorDetail);
  }

  return res.json() as Promise<T>;
}

// Job & Analysis APIs
export async function startAnalysis(data: {
  repo_url: string;
  level?: string;
  goal?: string;
  github_token?: string;
}): Promise<{ job_id: string }> {
  return request<{ job_id: string }>("/analyze", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

export async function getJobStatus(jobId: string): Promise<any> {
  return request<any>(`/status/${jobId}`);
}

export async function getGuide(jobId: string): Promise<any> {
  return request<any>(`/guide/${jobId}`);
}

export async function submitQuizAnswers(jobId: string, answers: any[]): Promise<any> {
  return request<any>(`/quiz/${jobId}/submit`, {
    method: "POST",
    body: JSON.stringify({ answers }),
  });
}

export async function adaptPlan(jobId: string): Promise<any> {
  return request<any>(`/adapt/${jobId}`, {
    method: "POST",
  });
}

// User & Progress APIs
export async function registerUser(data: any): Promise<any> {
  return request<any>("/api/auth/register", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

export async function loginUser(data: any): Promise<any> {
  return request<any>("/api/auth/login", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

export async function getMe(): Promise<any> {
  return request<any>("/api/auth/me");
}

export async function getUserJobs(): Promise<any[]> {
  return request<any[]>("/api/user/jobs");
}

export async function getUserSavedGuides(): Promise<any[]> {
  return request<any[]>("/api/user/saved");
}

export async function getUserProgress(jobId: string): Promise<any> {
  return request<any>(`/api/user/progress/${jobId}`);
}

export async function toggleDayCompletion(jobId: string, day: number, completed: boolean): Promise<any> {
  return request<any>(`/api/user/progress/${jobId}/day`, {
    method: "POST",
    body: JSON.stringify({ day, completed }),
  });
}

export async function toggleSaveGuide(jobId: string): Promise<any> {
  return request<any>(`/api/user/saved/${jobId}`, {
    method: "POST",
  });
}
