import { createRealtime, rawSql } from "@neon/realtime/server";
import { NextResponse } from "next/server";
import { getNeonServerConfig } from "@/lib/neon-env";
import { getPgPool } from "@/lib/neon-pg";

export async function GET() {
  const cfg = getNeonServerConfig();
  const report: Record<string, unknown> = {};

  // 1. Lakebase Postgres via node-postgres (pg)
  try {
    const pool = getPgPool();
    const res = await pool.query<{ db: string; users_count: string }>(
      "SELECT current_database() AS db, (SELECT count(*)::text FROM users) AS users_count"
    );
    report.postgres = {
      ok: true,
      database: res.rows[0]?.db,
      users_count: Number(res.rows[0]?.users_count ?? 0),
    };
  } catch (err) {
    report.postgres = {
      ok: false,
      error: err instanceof Error ? err.message : "Postgres check failed",
    };
  }

  // 2. Neon Auth (JWKS endpoint)
  try {
    const authRes = await fetch(cfg.authJwksUrl, { cache: "no-store" });
    const jwks = (await authRes.json()) as { keys?: unknown[] };
    report.auth = {
      ok: authRes.ok,
      status: authRes.status,
      jwks_keys: jwks.keys?.length ?? 0,
    };
  } catch (err) {
    report.auth = {
      ok: false,
      error: err instanceof Error ? err.message : "Auth check failed",
    };
  }

  // 3. Neon AI Gateway (/v1/models)
  try {
    const gwRes = await fetch(`${cfg.aiGatewayBaseUrl}/v1/models`, {
      headers: { Authorization: `Bearer ${cfg.aiGatewayToken}` },
      cache: "no-store",
    });
    const gwData = (await gwRes.json()) as {
      data?: Array<{ id: string; enabled?: boolean; unavailable_reason?: string }>;
    };
    const models = gwData.data ?? [];
    const enabled = models.filter((m) => m.enabled).map((m) => m.id);
    report.ai_gateway = {
      ok: gwRes.ok,
      status: gwRes.status,
      total_models: models.length,
      enabled_models: enabled.length,
      sample_enabled: enabled.slice(0, 5),
      unavailable_reason: models[0]?.unavailable_reason ?? null,
    };
  } catch (err) {
    report.ai_gateway = {
      ok: false,
      error: err instanceof Error ? err.message : "AI Gateway check failed",
    };
  }

  // 4. Neon Realtime (seal test)
  try {
    const rt = createRealtime({
      secret: cfg.realtimeSecret,
      db: cfg.dbName,
    });
    const sealed = await rt.seal({
      query: rawSql<{ id: string }>(
        "SELECT id FROM readiness_snapshots ORDER BY taken_at DESC LIMIT 1"
      ),
    });
    report.realtime = {
      ok: Boolean(sealed.capability && cfg.realtimeUrl),
      url: cfg.realtimeUrl,
      has_capability: Boolean(sealed.capability),
      expires_at: sealed.expiresAt,
    };
  } catch (err) {
    report.realtime = {
      ok: false,
      error: err instanceof Error ? err.message : "Realtime check failed",
    };
  }

  return NextResponse.json(report);
}
