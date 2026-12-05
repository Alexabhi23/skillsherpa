"use client";

import {
  createRealtimeClient,
  nodePostgresParsers,
  type SealedLiveQuery,
} from "@neon/realtime/client";
import { RealtimeProvider, useLiveQuery } from "@neon/realtime-react";
import { useCallback, useEffect, useState } from "react";
import { Tag } from "@/components/ui";

interface LiveReadinessRow {
  id: string;
  score: number;
  taken_at: string;
}

interface SealPayload {
  sealedQuery: SealedLiveQuery<LiveReadinessRow>;
  realtimeUrl: string;
}

async function fetchSealedReadiness(): Promise<SealPayload> {
  const res = await fetch("/api/realtime/seal", {
    method: "POST",
    credentials: "include",
  });
  if (!res.ok) {
    throw new Error(`Seal failed (${res.status})`);
  }
  return (await res.json()) as SealPayload;
}

function LiveReadinessBadge({
  sealedQuery,
  refreshQuery,
}: {
  sealedQuery: SealedLiveQuery<LiveReadinessRow>;
  refreshQuery: () => Promise<SealedLiveQuery<LiveReadinessRow>>;
}) {
  const { data, status } = useLiveQuery(sealedQuery, { refreshQuery });
  const latest = data?.[0];

  return (
    <div className="border-2 border-ink bg-surface px-3 py-2 flex flex-wrap items-center justify-between gap-2">
      <div className="flex items-center gap-2">
        <Tag variant={status === "error" ? "bad" : "ok"}>
          {status === "live"
            ? "REALTIME LIVE"
            : status === "stale"
              ? "REALTIME STALE"
              : status === "error"
                ? "REALTIME OFFLINE"
                : "REALTIME SYNC"}
        </Tag>
        <span className="font-mono text-xs text-ink">
          {data
            ? `${data.length} SNAPSHOTS STREAMED`
            : "CONNECTING TO NEON REALTIME..."}
        </span>
      </div>
      {latest ? (
        <span className="font-mono text-xs text-muted">
          LATEST SCORE: {latest.score}
        </span>
      ) : null}
    </div>
  );
}

export function RealtimeStatus() {
  const [payload, setPayload] = useState<SealPayload | null>(null);
  const [client, setClient] = useState<ReturnType<
    typeof createRealtimeClient
  > | null>(null);
  const [unavailable, setUnavailable] = useState(false);

  useEffect(() => {
    let cancelled = false;
    fetchSealedReadiness()
      .then((res) => {
        if (cancelled) return;
        setPayload(res);
        setClient(
          createRealtimeClient({
            url: res.realtimeUrl,
            parsers: nodePostgresParsers,
          })
        );
      })
      .catch(() => {
        if (!cancelled) setUnavailable(true);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const refreshQuery = useCallback(async () => {
    const next = await fetchSealedReadiness();
    return next.sealedQuery;
  }, []);

  if (unavailable || !payload || !client) {
    return null;
  }

  return (
    <RealtimeProvider client={client}>
      <LiveReadinessBadge
        sealedQuery={payload.sealedQuery}
        refreshQuery={refreshQuery}
      />
    </RealtimeProvider>
  );
}
