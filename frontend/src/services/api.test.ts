import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, get, post, url } from "./api";

afterEach(() => vi.unstubAllGlobals());

const respond = (status: number, body: unknown) =>
  vi.fn().mockResolvedValue(new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } }));

describe("api client", () => {
  it("drops empty parameters from query strings", () => {
    expect(url("/api/questions", { search: "", page: 2, recorded_only: undefined })).toBe("/api/questions?page=2");
  });

  it("turns structured backend errors into ApiError with code, hint and detail", async () => {
    vi.stubGlobal(
      "fetch",
      respond(422, { error: { code: "invalid_input", message: "needs confirmation", hint: "confirm it", detail: { generations: 5, requires_confirmation: true } } }),
    );
    const error = await post("/api/inference/generate", {}).catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    const api = error as ApiError;
    expect(api.status).toBe(422);
    expect(api.code).toBe("invalid_input");
    expect(api.hint).toBe("confirm it");
    expect(api.detail).toEqual({ generations: 5, requires_confirmation: true });
  });

  it("reports an unreachable backend with a startup hint", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    const error = (await get("/api/health").catch((e: unknown) => e)) as ApiError;
    expect(error.code).toBe("network");
    expect(error.hint).toContain("cqdp studio serve");
  });
});
