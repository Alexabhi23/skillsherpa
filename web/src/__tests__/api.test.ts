import { afterEach, describe, expect, it, vi } from "vitest";
import { api, ApiError } from "@/lib/api";

describe("api client", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("calls /api/roadmap/generate?exclude=sql when excludeIds are passed", async () => {
    const mockPayload = { id: "roadmap-1", weeks: [] };
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => mockPayload,
    });
    vi.stubGlobal("fetch", fetchMock);

    const res = await api.roadmap.generate(["sql"]);
    expect(res).toEqual(mockPayload);
    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe("/api/roadmap/generate?exclude=sql");
    expect(init.method).toBe("POST");
    expect(init.credentials).toBe("include");
  });

  it("sends JSON body on api.roadmap.acceptReplan", async () => {
    const mockPayload = { id: "roadmap-2", weeks: [] };
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => mockPayload,
    });
    vi.stubGlobal("fetch", fetchMock);

    const res = await api.roadmap.acceptReplan({ hours_per_week: 15 });
    expect(res).toEqual(mockPayload);
    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe("/api/roadmap/replan/accept");
    expect(init.method).toBe("POST");
    expect(init.body).toBe(JSON.stringify({ hours_per_week: 15 }));
    expect(init.headers).toMatchObject({
      "Content-Type": "application/json",
    });
  });

  it("throws ApiError with status and detail message on non-OK response", async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: false,
      status: 422,
      json: async () => ({ detail: "Invalid hours_per_week" }),
    });
    vi.stubGlobal("fetch", fetchMock);

    await expect(
      api.roadmap.acceptReplan({ hours_per_week: 15 })
    ).rejects.toSatisfy((err: unknown) => {
      return (
        err instanceof ApiError &&
        err.status === 422 &&
        err.message === "Invalid hours_per_week"
      );
    });
  });

  it("ApiError preserves status and message directly", () => {
    const err = new ApiError(404, "Not found");
    expect(err).toBeInstanceOf(Error);
    expect(err.status).toBe(404);
    expect(err.message).toBe("Not found");
  });
});
