/** Browser-side calls go to the BFF proxy `/api/staff/*` with the session cookies. */

export type FieldErrors = Record<string, string[]>;

export class StaffApiError extends Error {
  status: number;
  code: string;
  fieldErrors: FieldErrors;
  currentStatus?: string;

  constructor(status: number, body: { detail?: string; code?: string; field_errors?: FieldErrors; status?: string }) {
    super(body.detail ?? `Request failed (${status})`);
    this.status = status;
    this.code = body.code ?? "error";
    this.fieldErrors = body.field_errors ?? {};
    this.currentStatus = body.status;
  }
}

export type StaffFetchInit = {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  json?: unknown;
  body?: FormData;
  signal?: AbortSignal;
};

/** `/api/staff/<path>` without the trailing slash (Next would redirect it). */
export function proxyPath(path: string): string {
  const [route, query] = path.replace(/^\//, "").split("?");
  return `/api/staff/${route.replace(/\/$/, "")}${query ? `?${query}` : ""}`;
}

export type ActionResponse<T> = T & { warnings?: string[] };

export async function staffFetch<T = unknown>(path: string, init: StaffFetchInit = {}): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json" };
  let body: BodyInit | undefined;
  if (init.json !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(init.json);
  } else if (init.body) {
    body = init.body;
  }
  const res = await fetch(proxyPath(path), {
    method: init.method ?? (body ? "POST" : "GET"),
    headers,
    body,
    credentials: "same-origin",
    signal: init.signal,
  });
  if (res.status === 204) return undefined as T;
  const text = await res.text();
  const data = text ? JSON.parse(text) : {};
  if (!res.ok) throw new StaffApiError(res.status, data);
  return data as T;
}

/** Upload with progress (fetch has no upload progress), through the same proxy. */
export function staffUpload<T>(path: string, form: FormData, onProgress?: (pct: number) => void): Promise<T> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", proxyPath(path));
    xhr.setRequestHeader("Accept", "application/json");
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable && onProgress) onProgress(Math.round((e.loaded / e.total) * 100));
    };
    xhr.onload = () => {
      const data = xhr.responseText ? JSON.parse(xhr.responseText) : {};
      if (xhr.status >= 200 && xhr.status < 300) resolve(data as T);
      else reject(new StaffApiError(xhr.status, data));
    };
    xhr.onerror = () => reject(new StaffApiError(0, { detail: "Network error", code: "network" }));
    xhr.send(form);
  });
}
