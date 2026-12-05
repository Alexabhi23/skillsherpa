"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  Button,
  DataTable,
  EmptyState,
  LoadingBlock,
  Meter,
  Modal,
  Panel,
  type DataColumn,
} from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import type { ReplanPreview } from "@/lib/api-types";
import { RealtimeStatus } from "@/components/realtime-status";
import { useToastStore } from "@/lib/stores/toast-store";

interface DiffRow {
  week: string;
  before: string;
  after: string;
}

export default function DashboardPage() {
  const qc = useQueryClient();
  const pushToast = useToastStore((s) => s.push);

  const [diffModalOpen, setDiffModalOpen] = useState(false);
  const [replanPreview, setReplanPreview] = useState<ReplanPreview | null>(null);

  const dashQuery = useQuery({
    queryKey: ["dashboard"],
    queryFn: () => api.dashboard.get(),
  });

  const roadmapQuery = useQuery({
    queryKey: ["roadmap"],
    queryFn: () => api.roadmap.get(),
    retry: false,
  });

  const replanMutation = useMutation({
    mutationFn: () => api.roadmap.replan(),
    onSuccess: (preview) => {
      setReplanPreview(preview);
      setDiffModalOpen(true);
    },
    onError: (err) => {
      pushToast(
        "ERROR",
        err instanceof ApiError ? err.message : "Re-plan failed"
      );
    },
  });

  const acceptMutation = useMutation({
    mutationFn: () => api.roadmap.acceptReplan(),
    onSuccess: (next) => {
      setDiffModalOpen(false);
      qc.setQueryData(["roadmap"], next);
      qc.invalidateQueries({ queryKey: ["dashboard"] });
      pushToast("SAVED", "Roadmap updated");
    },
    onError: (err) => {
      pushToast(
        "ERROR",
        err instanceof ApiError ? err.message : "Could not accept plan"
      );
    },
  });

  if (dashQuery.isLoading) {
    return <LoadingBlock label="LOADING DASHBOARD..." />;
  }

  if (dashQuery.isError || !dashQuery.data) {
    return (
      <EmptyState
        title="DASHBOARD UNAVAILABLE"
        message="Complete onboarding and select a career role to track progress."
        actionLabel="Start onboarding"
        actionHref="/onboarding"
      />
    );
  }

  const dash = dashQuery.data;
  const streakCells = Array.from({ length: 7 }, (_, i) => i < dash.streak);

  const nextTask = roadmapQuery.data?.weeks
    .flatMap((w) => w.tasks.map((t) => ({ ...t, weekNo: w.week_no })))
    .find((t) => t.status !== "done");

  const trendData =
    dash.trend.length > 0
      ? dash.trend.map((pt) => ({
          date: pt.date.slice(5, 10),
          score: pt.score,
        }))
      : [{ date: "TODAY", score: dash.readiness }];

  const diffRows: DiffRow[] = (replanPreview?.after ?? []).slice(0, 8).map((w) => {
    const prevWeek = replanPreview?.before.find((pw) => pw.week_no === w.week_no);
    return {
      week: `W${w.week_no}`,
      before: prevWeek
        ? `${prevWeek.focus} (${prevWeek.task_count} tasks)`
        : "Not scheduled",
      after: `${w.focus} (${w.task_count} tasks)`,
    };
  });

  const diffCols: DataColumn<DiffRow>[] = [
    {
      key: "week",
      header: "WEEK",
      render: (r) => <span className="font-mono font-bold">{r.week}</span>,
    },
    {
      key: "before",
      header: "BEFORE",
      render: (r) => <span className="line-through text-muted">{r.before}</span>,
    },
    {
      key: "after",
      header: "AFTER",
      render: (r) => (
        <span>
          <span className="font-mono text-xs font-bold text-accent mr-1.5">+</span>
          {r.after}
        </span>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Dashboard</h1>
          <p className="font-mono text-xs uppercase text-muted">
            ACTIVE WEEK: W{dash.current_week}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button
            variant="secondary"
            disabled={replanMutation.isPending}
            onClick={() => replanMutation.mutate()}
          >
            {replanMutation.isPending ? "Re-planning..." : "Re-plan"}
          </Button>
          <Link href="/roadmap">
            <Button variant="primary">Next task</Button>
          </Link>
        </div>
      </div>

      <RealtimeStatus />

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <Panel title="READINESS">
          <Meter value={dash.readiness} tone="accent" />
        </Panel>

        <Panel title={`STREAK ${dash.streak} DAYS`}>
          <div className="space-y-3">
            <p className="font-mono text-[40px] font-bold leading-none text-ink">
              {dash.streak}
            </p>
            <div className="grid grid-cols-7 gap-1.5">
              {streakCells.map((active, i) => (
                <div
                  key={i}
                  className={[
                    "h-6 border-2 border-ink",
                    active ? "bg-ok" : "bg-paper",
                  ].join(" ")}
                />
              ))}
            </div>
          </div>
        </Panel>

        <Panel title="WEEKLY COMPLETION">
          <Meter value={dash.week_completion} unit="%" tone="ink" />
        </Panel>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Panel title="READINESS TREND" className="lg:col-span-2">
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={trendData}>
                <CartesianGrid stroke="#D4D4D0" strokeDasharray="0" />
                <XAxis
                  dataKey="date"
                  stroke="#111111"
                  tick={{ fontSize: 11, fontFamily: "monospace" }}
                />
                <YAxis
                  domain={[0, 100]}
                  stroke="#111111"
                  tick={{ fontSize: 11, fontFamily: "monospace" }}
                />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#FFFFFF",
                    border: "2px solid #111111",
                    borderRadius: 0,
                  }}
                />
                <Line
                  type="linear"
                  dataKey="score"
                  stroke="#1F4FFF"
                  strokeWidth={2}
                  strokeLinecap="square"
                  dot={{ r: 3, fill: "#111111", strokeWidth: 0 }}
                  isAnimationActive={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Panel>

        <Panel title="NEXT UP & MILESTONES">
          <div className="space-y-4">
            <div className="border-2 border-ink bg-surface p-3 space-y-2">
              <p className="font-mono text-xs font-bold uppercase text-muted">
                NEXT TASK
              </p>
              {nextTask ? (
                <>
                  <p className="text-sm font-semibold text-ink">
                    W{nextTask.weekNo}: {nextTask.title}
                  </p>
                  <p className="font-mono text-xs text-muted">
                    {nextTask.minutes} MIN
                  </p>
                </>
              ) : (
                <p className="text-sm text-muted">
                  Open roadmap to review or generate tasks.
                </p>
              )}
            </div>

            <div className="space-y-2">
              <p className="font-mono text-xs font-bold uppercase text-ink">
                COMPLETED MILESTONES
              </p>
              {dash.milestones.length === 0 ? (
                <p className="text-sm text-muted">No completed milestones yet.</p>
              ) : (
                <ul className="space-y-1.5">
                  {dash.milestones.map((m, idx) => (
                    <li
                      key={idx}
                      className="border border-line px-2.5 py-1.5 text-xs text-ink"
                    >
                      {m}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        </Panel>
      </div>

      <Modal
        open={diffModalOpen}
        onClose={() => setDiffModalOpen(false)}
        title="RE-PLAN: BEFORE / AFTER DIFF"
        footer={
          <div className="flex flex-wrap gap-2">
            <Button
              variant="secondary"
              size="sm"
              disabled={acceptMutation.isPending}
              onClick={() => setDiffModalOpen(false)}
            >
              Dismiss
            </Button>
            <Button
              variant="primary"
              size="sm"
              disabled={acceptMutation.isPending}
              onClick={() => acceptMutation.mutate()}
            >
              {acceptMutation.isPending ? "Saving..." : "Accept"}
            </Button>
          </div>
        }
      >
        <div className="space-y-4">
          {replanPreview?.replan_note ? (
            <div className="border-2 border-ink bg-surface p-3 space-y-1.5">
              <p className="text-sm font-semibold text-ink">
                {replanPreview.replan_note.summary}
              </p>
              <ul className="list-disc pl-4 space-y-1 text-xs text-muted">
                {replanPreview.replan_note.changes.map((c, idx) => (
                  <li key={idx}>{c}</li>
                ))}
              </ul>
            </div>
          ) : null}
          <DataTable
            columns={diffCols}
            rows={diffRows}
            rowKey={(r) => r.week}
            emptyText="No schedule changes returned."
          />
        </div>
      </Modal>
    </div>
  );
}
