import { describe, expect, it, vi, beforeEach } from "vitest";
import { feedbackApi, setStoredToken } from "./api";

describe("API service layer", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    const store: Record<string, string> = {};
    vi.stubGlobal("localStorage", {
      getItem: (k: string) => store[k] ?? null,
      setItem: (k: string, v: string) => {
        store[k] = v;
      },
      removeItem: (k: string) => {
        delete store[k];
      },
    });
  });

  it("attaches bearer token and builds query strings cleanly", async () => {
    setStoredToken("jwt-test-token");
    const mockFetch = vi.fn().mockResolvedValue({
      ok: true,
      headers: new Headers({ "content-type": "application/json" }),
      json: async () => ({ items: [], pagination: { page: 1, per_page: 15, total: 0, total_pages: 1 } }),
    });
    vi.stubGlobal("fetch", mockFetch);

    await feedbackApi.list({ page: 1, sentiment: "negative", state: "Maharashtra" });

    expect(mockFetch).toHaveBeenCalledTimes(1);
    const [url, init] = mockFetch.mock.calls[0];
    expect(url).toContain("/api/feedback?");
    expect(url).toContain("sentiment=negative");
    expect(url).toContain("state=Maharashtra");
    expect((init.headers as Headers).get("Authorization")).toBe("Bearer jwt-test-token");
  });

  it("parses structured backend ApiClientError payloads", async () => {
    const mockFetch = vi.fn().mockResolvedValue({
      ok: false,
      status: 422,
      headers: new Headers({ "content-type": "application/json" }),
      json: async () => ({
        error: { code: "VALIDATION_ERROR", message: "Feedback validation failed." },
      }),
    });
    vi.stubGlobal("fetch", mockFetch);

    await expect(
      feedbackApi.submit({ feedback_text: "bad", state: "Pune", district: "Pune" })
    ).rejects.toMatchObject({
      status: 422,
      code: "VALIDATION_ERROR",
      message: "Feedback validation failed.",
    });
  });
});
