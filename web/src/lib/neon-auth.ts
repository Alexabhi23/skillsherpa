import { createNeonAuth } from "@neon/auth/next/server";
import { getNeonServerConfig } from "./neon-env";

let cachedAuth: ReturnType<typeof createNeonAuth> | null = null;

export function getNeonAuth() {
  if (cachedAuth) return cachedAuth;
  const { authBaseUrl, authCookieSecret } = getNeonServerConfig();
  if (!authBaseUrl) {
    throw new Error("NEON_AUTH_BASE_URL is not configured");
  }
  cachedAuth = createNeonAuth({
    baseUrl: authBaseUrl,
    cookies: {
      secret: authCookieSecret,
    },
  });
  return cachedAuth;
}
