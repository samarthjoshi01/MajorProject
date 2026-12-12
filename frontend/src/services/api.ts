/** Thin typed client for the Studio API. All research values come from the backend. */

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly hint?: string;
  readonly detail?: unknown;

  constructor(status: number, code: string, message: string, hint?: string, detail?: unknown) {
    super(message);
    this.status = status;
    this.code = code;
    this.hint = hint;
    this.detail = detail;
  }
}

const BASE = import.meta.env.VITE_API_BASE ?? "";

async function parse<T>(response: Response): Promise<T> {
  const type = response.headers.get("content-type") ?? "";
  const body = type.includes("json") ? await response.json() : await response.text();
  if (!response.ok) {
    const err = (body as { error?: { code?: string; message?: string; hint?: string; detail?: unknown } })
      ?.error;
    throw new ApiError(
      response.status,
      err?.code ?? "http_error",
      err?.message ?? `Request failed (${response.status})`,
      err?.hint,
      err?.detail,
    );
  }
  return body as T;
}

export type Params = Record<string, string | number | boolean | null | undefined>;

export function url(path: string, params?: Params): string {
  const query = new URLSearchParams();
  for (const [k, v] of Object.entries(params ?? {})) {
    if (v !== undefined && v !== null && v !== "") query.set(k, String(v));
  }
  const qs = query.toString();
  return `${BASE}${path}${qs ? `?${qs}` : ""}`;
}

export async function get<T>(path: string, params?: Params, signal?: AbortSignal): Promise<T> {
  let response: Response;
  try {
    response = await fetch(url(path, params), { signal, headers: { Accept: "application/json" } });
  } catch (e) {
    if ((e as Error).name === "AbortError") throw e;
    throw new ApiError(0, "network", "The Studio backend is not reachable.", "Start it with `uv run cqdp studio serve`.");
  }
  return parse<T>(response);
}

export async function post<T>(path: string, body: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(url(path), {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "network", "The Studio backend is not reachable.", "Start it with `uv run cqdp studio serve`.");
  }
  return parse<T>(response);
}
