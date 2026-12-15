const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "/api/v1";

const ACCESS_KEY = "vp_access_token";
const REFRESH_KEY = "vp_refresh_token";
const ORG_KEY = "vp_selected_org";

export class ApiError extends Error {
  status: number;
  code: string;
  details?: unknown;

  constructor(status: number, code: string, message: string, details?: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export function getAccessToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(ACCESS_KEY);
}

export function getRefreshToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(REFRESH_KEY);
}

export function setTokens(tokens: { access_token: string; refresh_token: string }): void {
  window.localStorage.setItem(ACCESS_KEY, tokens.access_token);
  window.localStorage.setItem(REFRESH_KEY, tokens.refresh_token);
}

export function clearTokens(): void {
  if (typeof window === "undefined") return;
  window.localStorage.removeItem(ACCESS_KEY);
  window.localStorage.removeItem(REFRESH_KEY);
}

export function getStoredOrgId(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(ORG_KEY);
}

export function setStoredOrgId(orgId: string | null): void {
  if (typeof window === "undefined") return;
  if (orgId) window.localStorage.setItem(ORG_KEY, orgId);
  else window.localStorage.removeItem(ORG_KEY);
}

const AUTH_PATHS = ["/login", "/register", "/forgot-password", "/reset-password", "/verify-email", "/invite"];

function shouldRedirectToLogin(): boolean {
  if (typeof window === "undefined") return false;
  const path = window.location.pathname;
  if (path === "/") return false;
  return !AUTH_PATHS.some((authPath) => path.startsWith(authPath));
}

async function parseError(response: Response): Promise<ApiError> {
  let body: unknown = null;
  try {
    body = await response.json();
  } catch {
    body = null;
  }
  if (body && typeof body === "object") {
    const record = body as Record<string, unknown>;
    const message =
      typeof record.detail === "string"
        ? record.detail
        : "Something went wrong. Please try again.";
    const code = typeof record.error_type === "string" ? record.error_type : "request_failed";
    return new ApiError(response.status, code, message, record.errors);
  }
  return new ApiError(response.status, "request_failed", "Something went wrong. Please try again.");
}

let refreshPromise: Promise<boolean> | null = null;

async function refreshSession(): Promise<boolean> {
  const refreshToken = getRefreshToken();
  if (!refreshToken) return false;
  if (!refreshPromise) {
    refreshPromise = (async () => {
      try {
        const response = await fetch(`${API_BASE}/auth/refresh`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ refresh_token: refreshToken }),
        });
        if (!response.ok) {
          clearTokens();
          return false;
        }
        const data = (await response.json()) as {
          access_token: string;
          refresh_token: string;
        };
        setTokens(data);
        return true;
      } catch {
        clearTokens();
        return false;
      } finally {
        refreshPromise = null;
      }
    })();
  }
  return refreshPromise;
}

interface ApiOptions {
  method?: "GET" | "POST" | "PATCH" | "PUT" | "DELETE";
  body?: unknown;
  formData?: FormData;
  auth?: boolean;
  retryOn401?: boolean;
  signal?: AbortSignal;
}

export async function apiFetch<T>(path: string, options: ApiOptions = {}): Promise<T> {
  const { method = "GET", body, formData, auth = true, retryOn401 = true, signal } = options;

  const doRequest = async (): Promise<Response> => {
    const headers: Record<string, string> = { Accept: "application/json" };
    if (body !== undefined && !formData) headers["Content-Type"] = "application/json";
    if (auth) {
      const token = getAccessToken();
      if (token) headers.Authorization = `Bearer ${token}`;
    }
    return fetch(`${API_BASE}${path}`, {
      method,
      headers,
      body: formData ?? (body === undefined ? undefined : JSON.stringify(body)),
      signal,
    });
  };

  let response = await doRequest();

  if (response.status === 401 && auth && retryOn401) {
    const refreshed = await refreshSession();
    if (refreshed) {
      response = await doRequest();
    } else if (shouldRedirectToLogin()) {
      const next = encodeURIComponent(window.location.pathname + window.location.search);
      window.location.assign(`/login?next=${next}`);
      throw new ApiError(401, "session_expired", "Your session has expired. Please sign in again.");
    }
  }

  if (!response.ok) {
    throw await parseError(response);
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export async function apiFetchBlob(path: string): Promise<Blob> {
  const doRequest = async (): Promise<Response> => {
    const headers: Record<string, string> = { Accept: "*/*" };
    const token = getAccessToken();
    if (token) headers.Authorization = `Bearer ${token}`;
    return fetch(`${API_BASE}${path}`, { headers });
  };

  let response = await doRequest();
  if (response.status === 401 && (await refreshSession())) {
    response = await doRequest();
  }
  if (!response.ok) {
    throw await parseError(response);
  }
  return response.blob();
}

export function downloadBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}
