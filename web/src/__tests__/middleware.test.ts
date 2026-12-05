import { NextRequest } from "next/server";
import { describe, expect, it } from "vitest";
import { middleware } from "@/middleware";

describe("middleware", () => {
  it("redirects unauthenticated requests to /dashboard to /login?next=%2Fdashboard", () => {
    const req = new NextRequest("http://127.0.0.1:3000/dashboard");
    const res = middleware(req);

    expect(res.status).toBe(307);
    const location = res.headers.get("location");
    expect(location).not.toBeNull();
    const redirectUrl = new URL(location!);
    expect(redirectUrl.pathname + redirectUrl.search).toBe(
      "/login?next=%2Fdashboard"
    );
  });

  it("allows requests with session_token cookie through", () => {
    const req = new NextRequest("http://127.0.0.1:3000/dashboard", {
      headers: {
        cookie: "session_token=test-session-token",
      },
    });
    const res = middleware(req);

    expect(res.status).toBe(200);
    expect(res.headers.get("location")).toBeNull();
    expect(res.headers.get("x-middleware-next")).toBe("1");
  });

  it("allows requests with neon-auth.session_token cookie through", () => {
    const req = new NextRequest("http://127.0.0.1:3000/dashboard", {
      headers: {
        cookie: "neon-auth.session_token=neon-test-token",
      },
    });
    const res = middleware(req);

    expect(res.status).toBe(200);
    expect(res.headers.get("location")).toBeNull();
    expect(res.headers.get("x-middleware-next")).toBe("1");
  });
});
