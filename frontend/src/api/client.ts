const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "/api";

/** Must match CSRF_HEADER/CSRF_VALUE in backend/app/main.py. */
const CSRF_HEADERS = { "X-Requested-With": "campus-connection" };

export const API_UNAVAILABLE_MESSAGE =
  "Can't reach the Campus Connection server. Make sure the backend is running (see README → Run the backend) and try again.";

export class ApiError extends Error {
  readonly status: number | null;
  readonly unavailable: boolean;

  constructor(message: string, status: number | null, unavailable = false) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.unavailable = unavailable;
  }
}

// The auth provider registers a handler so any 401 (expired/revoked session)
// signs the user out of the UI.
let unauthorizedHandler: (() => void) | null = null;
export function setUnauthorizedHandler(handler: (() => void) | null) {
  unauthorizedHandler = handler;
}

interface ValidationIssue {
  loc?: (string | number)[];
  msg?: string;
}

function messageFromDetail(detail: unknown, status: number): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail.length > 0) {
    // FastAPI/Pydantic validation errors: show the first one in plain words.
    const issue = detail[0] as ValidationIssue;
    const field = issue.loc?.filter((p) => p !== "body").join(".");
    const msg = (issue.msg ?? "Invalid value").replace(/^Value error, /, "");
    if (msg.startsWith("Extra inputs")) return `"${field}" can't be changed here.`;
    return field ? `${field.replace(/_/g, " ")}: ${msg}` : msg;
  }
  return `Request failed (${status}).`;
}

async function request<T>(method: string, path: string, body?: unknown, init?: RequestInit): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json" };
  if (method !== "GET") Object.assign(headers, CSRF_HEADERS);
  if (body !== undefined) headers["Content-Type"] = "application/json";

  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      ...init,
      method,
      credentials: "same-origin",
      headers: { ...headers, ...(init?.headers as Record<string, string> | undefined) },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch (e) {
    if (e instanceof DOMException && e.name === "AbortError") throw e;
    throw new ApiError(API_UNAVAILABLE_MESSAGE, null, true);
  }

  const isJson = res.headers.get("content-type")?.includes("application/json") ?? false;

  if (!res.ok) {
    // The Vite proxy answers 5xx with a non-JSON body when FastAPI is down.
    if (!isJson && res.status >= 500) throw new ApiError(API_UNAVAILABLE_MESSAGE, res.status, true);
    const payload = isJson ? ((await res.json().catch(() => null)) as { detail?: unknown } | null) : null;
    if (res.status === 401 && path !== "/auth/login") unauthorizedHandler?.();
    throw new ApiError(messageFromDetail(payload?.detail, res.status), res.status, res.status === 503);
  }

  if (res.status === 204) return undefined as T;
  if (!isJson) throw new ApiError(API_UNAVAILABLE_MESSAGE, res.status, true);
  return (await res.json()) as T;
}

export const apiGet = <T>(path: string, init?: RequestInit) => request<T>("GET", path, undefined, init);
export const apiPost = <T>(path: string, body?: unknown) => request<T>("POST", path, body);
export const apiPatch = <T>(path: string, body?: unknown) => request<T>("PATCH", path, body);

export const apiPut = <T>(path: string, body?: unknown) => request<T>("PUT", path, body);
export const apiDelete = <T>(path: string) => request<T>("DELETE", path);

/**
 * POST multipart form data with upload progress (fetch can't report upload
 * progress, so this uses XMLHttpRequest). Errors match apiGet/apiPost.
 */
export function apiUpload<T>(path: string, form: FormData, onProgress?: (fraction: number) => void): Promise<T> {
  return new Promise<T>((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_BASE}${path}`);
    xhr.withCredentials = true;
    xhr.setRequestHeader("Accept", "application/json");
    xhr.setRequestHeader("X-Requested-With", CSRF_HEADERS["X-Requested-With"]);
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) onProgress?.(e.loaded / e.total);
    };
    xhr.onerror = () => reject(new ApiError(API_UNAVAILABLE_MESSAGE, null, true));
    xhr.onload = () => {
      const isJson = xhr.getResponseHeader("content-type")?.includes("application/json") ?? false;
      let payload: unknown = null;
      if (isJson) {
        try {
          payload = JSON.parse(xhr.responseText);
        } catch {
          payload = null;
        }
      }
      if (xhr.status >= 200 && xhr.status < 300) return resolve(payload as T);
      if (!isJson && xhr.status >= 500) return reject(new ApiError(API_UNAVAILABLE_MESSAGE, xhr.status, true));
      if (xhr.status === 401) unauthorizedHandler?.();
      reject(new ApiError(messageFromDetail((payload as { detail?: unknown } | null)?.detail, xhr.status), xhr.status));
    };
    xhr.send(form);
  });
}
