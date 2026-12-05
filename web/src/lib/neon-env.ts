import { existsSync, readFileSync } from "node:fs";
import path from "node:path";

let envLoaded = false;

function loadRootEnvOnce(): void {
  if (envLoaded) return;
  envLoaded = true;

  const candidates = [
    path.resolve(process.cwd(), ".env"),
    path.resolve(process.cwd(), ".env.local"),
    path.resolve(process.cwd(), "../.env"),
  ];

  for (const filePath of candidates) {
    if (!existsSync(/*turbopackIgnore: true*/ filePath)) continue;
    const raw = readFileSync(/*turbopackIgnore: true*/ filePath, "utf8");
    for (const line of raw.split(/\r?\n/)) {
      const trimmed = line.trim();
      if (!trimmed || trimmed.startsWith("#")) continue;
      const eq = trimmed.indexOf("=");
      if (eq <= 0) continue;
      const key = trimmed.slice(0, eq).trim();
      const val = trimmed.slice(eq + 1).trim().replace(/^["']|["']$/g, "");
      if (!process.env[key]) {
        process.env[key] = val;
      }
    }
  }
}

export interface NeonServerConfig {
  databaseUrl: string;
  dbName: string;
  authBaseUrl: string;
  authJwksUrl: string;
  authCookieSecret: string;
  aiGatewayBaseUrl: string;
  aiGatewayToken: string;
  realtimeUrl: string;
  realtimeSecret: string;
  apiUrl: string;
}

export function getNeonServerConfig(): NeonServerConfig {
  loadRootEnvOnce();
  const databaseUrl = process.env.DATABASE_URL || "";
  const dbName =
    databaseUrl.split("/").pop()?.split("?")[0] || "neondb";

  return {
    databaseUrl,
    dbName,
    authBaseUrl: process.env.NEON_AUTH_BASE_URL || "",
    authJwksUrl: process.env.NEON_AUTH_JWKS_URL || "",
    authCookieSecret:
      process.env.NEON_AUTH_COOKIE_SECRET ||
      "skillsherpa-dev-cookie-secret-minimum-32-chars",
    aiGatewayBaseUrl: process.env.NEON_AI_GATEWAY_BASE_URL || "",
    aiGatewayToken: process.env.NEON_AI_GATEWAY_TOKEN || "",
    realtimeUrl: process.env.NEON_REALTIME_URL || "",
    realtimeSecret: process.env.NEON_REALTIME_SECRET || "",
    apiUrl: process.env.API_URL || "http://127.0.0.1:8000",
  };
}
