import { createRealtime, rawSql } from "@neon/realtime/server";
import { NextResponse } from "next/server";
import { getNeonServerConfig } from "@/lib/neon-env";

export interface LiveReadinessRow {
  id: string;
  score: number;
  taken_at: string;
}

export async function POST(request: Request) {
  const cfg = getNeonServerConfig();
  if (!cfg.realtimeSecret || !cfg.realtimeUrl) {
    return NextResponse.json(
      { error: "Neon Realtime is not configured" },
      { status: 503 }
    );
  }

  const cookieHeader = request.headers.get("cookie") || "";
  const meRes = await fetch(`${cfg.apiUrl}/api/auth/me`, {
    headers: { cookie: cookieHeader },
    cache: "no-store",
  });

  if (!meRes.ok) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  const user = (await meRes.json()) as { id: string };
  const realtime = createRealtime({
    secret: cfg.realtimeSecret,
    db: cfg.dbName,
  });

  const query = rawSql<LiveReadinessRow>(
    `SELECT id, score, taken_at FROM readiness_snapshots WHERE user_id = $1 ORDER BY taken_at DESC LIMIT 10`,
    [user.id]
  );

  const sealedQuery = await realtime.seal({ query });
  return NextResponse.json({
    sealedQuery,
    realtimeUrl: cfg.realtimeUrl,
  });
}
