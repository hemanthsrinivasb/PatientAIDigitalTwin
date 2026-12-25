/** The only place that talks to the backend. */
export const API = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000") + "/api/v1";

export class ApiError extends Error {
  constructor(message: string, public status: number) { super(message); }
}

// Kept in memory only: a script on another page or a later visitor cannot read it.
let token: string | null = null;
let refreshing: Promise<boolean> | null = null;
let onEnd: () => void = () => {};

export const setToken = (value: string | null) => { token = value; };
export const onSessionEnd = (handler: () => void) => { onEnd = handler; };

/** Trade the HttpOnly cookie for a new access token. Parallel callers share one request. */
export function refreshSession(): Promise<boolean> {
  refreshing ??= fetch(`${API}/auth/refresh`, { method: "POST", credentials: "include" })
    .then(async (response) => {
      if (response.status >= 500) throw new ApiError("The server is not responding. Try again.", response.status);
      token = response.ok ? (await response.json()).access_token : null;
      return response.ok;
    })
    .finally(() => { refreshing = null; });
  return refreshing;
}

async function send(path: string, init: RequestInit): Promise<Response> {
  const headers = new Headers(init.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  try {
    return await fetch(API + path, { ...init, headers, credentials: "include" });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ApiError("Cannot reach the server. Check your connection and try again.", 0);
  }
}

async function failure(response: Response) {
  const body = await response.json().catch(() => null);
  return new ApiError(typeof body?.detail === "string" ? body.detail : "Something went wrong. Try again.", response.status);
}

export async function raw(path: string, init: RequestInit = {}): Promise<Response> {
  let response = await send(path, init);
  if (response.status === 401 && !path.startsWith("/auth/login") && !path.startsWith("/auth/register")) {
    if (await refreshSession()) response = await send(path, init);
    else onEnd();
  }
  if (!response.ok) throw await failure(response);
  return response;
}

export async function api<T = unknown>(path: string, method = "GET", body?: unknown): Promise<T> {
  const response = await raw(path, body === undefined ? { method } : {
    method, body: JSON.stringify(body), headers: { "Content-Type": "application/json" },
  });
  return (response.status === 204 ? undefined : await response.json()) as T;
}

/** Multipart upload with progress from 0 to 1 (fetch cannot report it). */
export async function upload<T>(path: string, form: FormData, onProgress: (share: number) => void, method = "POST"): Promise<T> {
  const attempt = () => new Promise<{ status: number; body: string }>((resolve, reject) => {
    const request = new XMLHttpRequest();
    request.open(method, API + path);
    request.withCredentials = true;
    if (token) request.setRequestHeader("Authorization", `Bearer ${token}`);
    request.upload.onprogress = (event) => event.lengthComputable && onProgress(event.loaded / event.total);
    request.onload = () => resolve({ status: request.status, body: request.responseText });
    request.onerror = () => reject(new ApiError("The upload was interrupted. Try again.", 0));
    request.send(form);
  });
  let result = await attempt();
  if (result.status === 401 && await refreshSession()) result = await attempt();
  let body = null;
  try { body = JSON.parse(result.body); } catch { /* an error page from a proxy */ }
  if (result.status >= 300) throw new ApiError(typeof body?.detail === "string" ? body.detail : "The upload failed. Try again.", result.status);
  return body as T;
}

export async function download(path: string, name: string) {
  const blob = await (await raw(path)).blob();
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 10_000);
}

/** Read server-sent events from a POST request. */
export async function stream(path: string, body: unknown, onEvent: (name: string, data: Record<string, unknown>) => void, signal: AbortSignal) {
  const response = await raw(path, {
    method: "POST", body: JSON.stringify(body), headers: { "Content-Type": "application/json" }, signal,
  });
  const reader = response.body!.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) return;
    buffer += value;
    const blocks = buffer.split("\n\n");
    buffer = blocks.pop()!;
    for (const block of blocks) {
      const name = /^event: (.+)$/m.exec(block)?.[1];
      const data = /^data: (.+)$/m.exec(block)?.[1];
      if (name && data) onEvent(name, JSON.parse(data));
    }
  }
}
