const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";
const AUTH_STORAGE_KEY = "stocknova.auth";

export class ApiError extends Error {
  status: number;
  /** The parsed JSON body of a non-ok response, when there was one — e.g. a 402
   * login rejection's `entitlements` payload, or a 409 `entitlements_stale` code. */
  payload: unknown;

  constructor(status: number, message: string, payload?: unknown) {
    super(message);
    this.status = status;
    this.payload = payload;
    this.name = "ApiError";
  }
}

export interface StoredAuthUser {
  id: string;
  email: string;
  is_platform_admin?: boolean;
  platform_role?: string | null;
}

export interface StoredAuthOrg {
  id: string;
  name: string;
  slug: string;
}

export interface StoredAuthEntitlements {
  edition: string;
  access: boolean;
  grace: boolean;
  features: Record<string, boolean>;
  plan_code: string | null;
  status: string | null;
  role: string | null;
  seats_used: number;
  seat_limit: number | null;
  accounts_used: number;
  account_limit: number | null;
  entitlements_ver: number;
}

export interface StoredAuth {
  access_token: string | null;
  refresh_token: string | null;
  user: StoredAuthUser | null;
  org: StoredAuthOrg | null;
  entitlements: StoredAuthEntitlements | null;
}

const EMPTY_AUTH: StoredAuth = {
  access_token: null,
  refresh_token: null,
  user: null,
  org: null,
  entitlements: null,
};

export function readStoredAuth(): StoredAuth {
  try {
    const raw = localStorage.getItem(AUTH_STORAGE_KEY);
    if (!raw) return EMPTY_AUTH;
    // Spread over EMPTY_AUTH so a session stored before `org`/`entitlements`
    // existed still parses into well-formed nulls rather than `undefined`.
    return { ...EMPTY_AUTH, ...(JSON.parse(raw) as Partial<StoredAuth>) };
  } catch {
    return EMPTY_AUTH;
  }
}

export function writeStoredAuth(auth: StoredAuth): void {
  localStorage.setItem(AUTH_STORAGE_KEY, JSON.stringify(auth));
}

export function clearStoredAuth(): void {
  localStorage.removeItem(AUTH_STORAGE_KEY);
}

interface RequestOptions {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  body?: unknown;
  query?: Record<string, string | number | undefined>;
  signal?: AbortSignal;
  /** Auth endpoints (login/register/refresh) opt out of the 401-triggered refresh-and-retry
   * dance below — refreshing in response to a failed login attempt makes no sense. */
  skipAuthRefresh?: boolean;
}

function buildUrl(path: string, query?: RequestOptions["query"]): string {
  // VITE_API_BASE_URL may include a path prefix (e.g. https://us.nextiquity.com/api).
  // new URL("/billing/plans", base) drops that prefix because a leading "/" is an
  // absolute path on the host. Concatenate instead so path-prefixed bases work.
  const base = API_BASE_URL.replace(/\/$/, "");
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const url = new URL(`${base}${normalizedPath}`);
  if (query) {
    for (const [key, value] of Object.entries(query)) {
      if (value !== undefined) url.searchParams.set(key, String(value));
    }
  }
  return url.toString();
}

function buildRequestInit(options: RequestOptions, accessToken: string | null): RequestInit {
  const { method = "GET", body } = options;
  const headers: Record<string, string> = {};

  if (accessToken) headers.Authorization = `Bearer ${accessToken}`;

  let requestBody: BodyInit | undefined;
  if (body instanceof FormData) {
    requestBody = body;
  } else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    requestBody = JSON.stringify(body);
  }

  return { method, headers, body: requestBody, signal: options.signal };
}

let refreshPromise: Promise<string | null> | null = null;

async function refreshAccessToken(): Promise<string | null> {
  const stored = readStoredAuth();
  if (!stored.refresh_token) return null;

  if (!refreshPromise) {
    refreshPromise = fetch(buildUrl("/auth/refresh"), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: stored.refresh_token }),
    })
      .then(async (response) => {
        if (!response.ok) {
          clearStoredAuth();
          return null;
        }
        // The backend rotates the refresh token on every call (see
        // app.db.models.refresh_token) — the old one stops working the
        // instant this response lands, so it MUST be persisted here too, not
        // just the access token. Skipping this would make the next 401's
        // reactive refresh look like a replayed/stolen token and sign the
        // whole session out.
        // The workspace and entitlements come back with the new tokens and
        // can differ from the stored ones (a membership that ended, a plan
        // change) — keeping the stale copies left the UI showing a workspace
        // the token could no longer use.
        const data = (await response.json()) as {
          access_token: string;
          refresh_token: string;
          org?: StoredAuth["org"];
          entitlements?: StoredAuth["entitlements"];
        };
        writeStoredAuth({
          ...stored,
          access_token: data.access_token,
          refresh_token: data.refresh_token,
          org: data.org ?? null,
          entitlements: data.entitlements ?? null,
        });
        return data.access_token;
      })
      .catch(() => {
        clearStoredAuth();
        return null;
      })
      .finally(() => {
        refreshPromise = null;
      });
  }

  return refreshPromise;
}

// FastAPI's own request-validation errors (422s Pydantic raises before a route's
// body even runs) shape `detail` as an array of {msg, loc, ...}, not the plain
// string every app-level `AppError` (see the backend's exceptions.py) returns —
// rendering that array directly produces the unreadable "[object Object]".
function extractErrorMessage(detail: unknown, fallback: string): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    const messages = detail
      .map((entry) => (entry && typeof entry === "object" && "msg" in entry ? String(entry.msg) : null))
      .filter((msg): msg is string => msg !== null)
      .map((msg) => msg.replace(/^Value error, /, ""));
    if (messages.length > 0) return messages.join(" ");
  }
  return fallback;
}

async function toResult<T>(response: Response): Promise<T> {
  if (!response.ok) {
    let message = response.statusText;
    let payload: unknown;
    try {
      payload = await response.json();
      message = extractErrorMessage((payload as { detail?: unknown }).detail, message);
    } catch {
      // Response body was not JSON; fall back to statusText.
    }
    throw new ApiError(response.status, message, payload);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const stored = readStoredAuth();
  const url = buildUrl(path, options.query);

  let response = await fetch(url, buildRequestInit(options, stored.access_token));

  if (response.status === 401 && !options.skipAuthRefresh && stored.refresh_token) {
    const newAccessToken = await refreshAccessToken();
    if (newAccessToken) {
      response = await fetch(url, buildRequestInit(options, newAccessToken));
    }
  }

  return toResult<T>(response);
}

/** For endpoints that return a file body (e.g. a CSV export) rather than
 * JSON — `apiRequest`'s `toResult` always calls `.json()`, which can't
 * handle this. Triggers a browser download via a synthetic `<a>` click, the
 * same pattern `CsvUploadForm`'s client-built template download already
 * uses, just fed from a real fetch response instead of an in-memory string. */
export async function downloadFile(path: string, query: RequestOptions["query"], filename: string): Promise<void> {
  const stored = readStoredAuth();
  const url = buildUrl(path, query);
  const response = await fetch(url, buildRequestInit({}, stored.access_token));
  if (!response.ok) {
    let message = response.statusText;
    try {
      const payload = await response.json();
      message = extractErrorMessage((payload as { detail?: unknown }).detail, message);
    } catch {
      // Response body was not JSON; fall back to statusText.
    }
    throw new ApiError(response.status, message);
  }

  const blob = await response.blob();
  const objectUrl = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = objectUrl;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(objectUrl);
}
