const API_BASE = (import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api").replace(/\/$/, "");

let csrfToken = "";

async function refreshCsrfToken(): Promise<string> {
  const response = await fetch(`${API_BASE}/auth/csrf/`, { credentials: "include" });
  if (!response.ok) throw new Error("Unable to initialise secure session protection.");
  const data = await response.json() as { csrfToken?: string };
  if (!data.csrfToken) throw new Error("The server did not provide a CSRF token.");
  csrfToken = data.csrfToken;
  return csrfToken;
}

export async function apiFetch(path: string, options: RequestInit = {}): Promise<Response> {
  const method = (options.method || "GET").toUpperCase();
  const headers = new Headers(options.headers);
  if (options.body && !(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (!["GET", "HEAD", "OPTIONS", "TRACE"].includes(method)) {
    if (!csrfToken) await refreshCsrfToken();
    headers.set("X-CSRFToken", csrfToken);
  }
  let response = await fetch(`${API_BASE}${path}`, { ...options, method, headers, credentials: "include" });
  if (response.status === 403 && !["GET", "HEAD", "OPTIONS", "TRACE"].includes(method)) {
    await refreshCsrfToken();
    headers.set("X-CSRFToken", csrfToken);
    response = await fetch(`${API_BASE}${path}`, { ...options, method, headers, credentials: "include" });
  }
  return response;
}

export async function readApiError(response: Response, fallback: string): Promise<string> {
  try {
    const data: unknown = await response.clone().json();
    if (typeof data === "object" && data !== null) {
      const record = data as Record<string, unknown>;
      if (typeof record.detail === "string") return record.detail;
      return Object.entries(record).map(([key, value]) => `${key}: ${Array.isArray(value) ? value.join(", ") : String(value)}`).join(" ");
    }
  } catch { /* response may have no JSON body */ }
  return fallback;
}
