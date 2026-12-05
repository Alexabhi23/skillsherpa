"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronDown, ChevronRight } from "lucide-react";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useRef, useState } from "react";
import {
  Button,
  EmptyState,
  LoadingBlock,
  Panel,
  TaskItem,
  WeekTimeline,
  type WeekCellItem,
} from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import type { RoadmapResponse, WeekInfo } from "@/lib/api-types";
import { useToastStore } from "@/lib/stores/toast-store";

function RoadmapContent() {
  const searchParams = useSearchParams();
  const shouldGenerate = searchParams.get("generate") === "1";
  const exclude = searchParams.get("exclude");
  const qc = useQueryClient();
  const pushToast = useToastStore((s) => s.push);
  const autoTriggered = useRef(false);

  const [selectedWeek, setSelectedWeek] = useState<number | null>(null);
  const [expandedWeeks, setExpandedWeeks] = useState<Record<number, boolean>>(
    {}
  );
  const [streamingWeeks, setStreamingWeeks] = useState<WeekInfo[]>([]);

  const roadmapQuery = useQuery({
    queryKey: ["roadmap"],
    queryFn: () => api.roadmap.get(),
    retry: false,
  });

  const generateMutation = useMutation({
    mutationFn: async () => {
      setStreamingWeeks([]);
      const streamUrl = `/api/roadmap/stream?generate=1${
        exclude ? `&exclude=${encodeURIComponent(exclude)}` : ""
      }`;
      const res = await fetch(streamUrl, {
        credentials: "include",
      });
      if (!res.ok) {
        let detail = "Could not generate roadmap";
        try {
          const payload = (await res.json()) as {
            detail?: string;
            message?: string;
          };
          detail = payload.detail || payload.message || detail;
        } catch {
          // keep fallback detail
        }
        throw new ApiError(res.status, detail);
      }
      if (res.body) {
        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });
          const parts = buffer.split("\n\n");
          buffer = parts.pop() || "";
          for (const part of parts) {
            const line = part.trim();
            if (!line.startsWith("data:")) continue;
            const raw = line.slice(5).trim();
            if (raw === "[DONE]") continue;
            try {
              const weekObj = JSON.parse(raw) as WeekInfo;
              setStreamingWeeks((prev) => [...prev, weekObj]);
            } catch {
              // ignore non-json SSE line
            }
          }
        }
      }
    },
    onSuccess: async () => {
      setSelectedWeek(null);
      await qc.invalidateQueries({ queryKey: ["roadmap"] });
      await qc.invalidateQueries({ queryKey: ["dashboard"] });
      pushToast("SAVED", "Roadmap generated");
    },
    onError: (err) => {
      pushToast(
        "ERROR",
        err instanceof ApiError ? err.message : "Could not generate roadmap"
      );
    },
  });

  const mutateGenerateRef = useRef(generateMutation.mutate);

  useEffect(() => {
    mutateGenerateRef.current = generateMutation.mutate;
  }, [generateMutation.mutate]);

  useEffect(() => {
    if (shouldGenerate && !autoTriggered.current) {
      autoTriggered.current = true;
      mutateGenerateRef.current();
    }
  }, [shouldGenerate]);

  const toggleMutation = useMutation({
    mutationFn: (vars: { taskId: string; status: "todo" | "done" }) =>
      api.dashboard.toggleTask({ task_id: vars.taskId, status: vars.status }),
    onMutate: async ({ taskId, status }) => {
      await qc.cancelQueries({ queryKey: ["roadmap"] });
      const prev = qc.getQueryData<RoadmapResponse>(["roadmap"]);
      if (prev) {
        qc.setQueryData<RoadmapResponse>(["roadmap"], {
          ...prev,
          weeks: prev.weeks.map((w) => ({
            ...w,
            tasks: w.tasks.map((t) =>
              t.id === taskId ? { ...t, status } : t
            ),
          })),
        });
      }
      return { prev };
    },
    onError: (err, _vars, ctx) => {
      if (ctx?.prev) {
        qc.setQueryData(["roadmap"], ctx.prev);
      }
      pushToast(
        "ERROR",
        err instanceof ApiError ? err.message : "Could not update task"
      );
    },
    onSettled: () => {
      qc.invalidateQueries({ queryKey: ["roadmap"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });

  if (generateMutation.isPending) {
    return (
      <div className="space-y-4">
        <LoadingBlock
          label={`STREAMING ROADMAP (${streamingWeeks.length} WEEKS RECEIVED)...`}
        />
        {streamingWeeks.map((w) => (
          <Panel key={w.id} title={`WEEK ${w.week_no}: ${w.focus}`}>
            <p className="text-sm text-muted">Milestone: {w.milestone}</p>
          </Panel>
        ))}
      </div>
    );
  }

  if (roadmapQuery.isLoading) {
    return <LoadingBlock label="LOADING ROADMAP..." />;
  }

  const roadmap = roadmapQuery.data;
  if (!roadmap || roadmap.weeks.length === 0) {
    return (
      <EmptyState
        title="NO ACTIVE ROADMAP"
        message="Review your gaps or build a weekly roadmap for your selected role."
        actionLabel="Build roadmap"
        onAction={() => generateMutation.mutate()}
      />
    );
  }

  const firstIncomplete =
    roadmap.weeks.find((w) => w.tasks.some((t) => t.status !== "done"))
      ?.week_no ?? roadmap.weeks[0].week_no;

  const activeWeekNo = selectedWeek ?? firstIncomplete;
  const activeWeek =
    roadmap.weeks.find((w) => w.week_no === activeWeekNo) ?? roadmap.weeks[0];

  const timelineCells: WeekCellItem[] = roadmap.weeks.map((w) => {
    const allDone =
      w.tasks.length > 0 && w.tasks.every((t) => t.status === "done");
    if (allDone) return { weekNo: w.week_no, status: "done" };
    if (w.week_no === firstIncomplete)
      return { weekNo: w.week_no, status: "current" };
    if (w.week_no < firstIncomplete)
      return { weekNo: w.week_no, status: "missed" };
    return { weekNo: w.week_no, status: "upcoming" };
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Study roadmap</h1>
          <p className="font-mono text-xs uppercase text-muted">
            ROLE: {roadmap.role_id} | VERSION {roadmap.version}
          </p>
        </div>
        <Button variant="secondary" onClick={() => generateMutation.mutate()}>
          Regenerate plan
        </Button>
      </div>

      <Panel title="WEEK TIMELINE">
        <WeekTimeline
          weeks={timelineCells}
          selectedWeek={activeWeek.week_no}
          onSelectWeek={(n) => setSelectedWeek(n)}
        />
      </Panel>

      <Panel
        title={`THIS WEEK — W${activeWeek.week_no}: ${activeWeek.focus.toUpperCase()}`}
        rightSlot={
          <span className="font-mono text-xs font-bold uppercase text-muted">
            {activeWeek.hours_budget} H BUDGET
          </span>
        }
      >
        <p className="text-sm font-semibold text-ink mb-4">
          Milestone: {activeWeek.milestone}
        </p>
        <div className="space-y-3">
          {activeWeek.tasks.map((task) => (
            <TaskItem
              key={task.id}
              id={task.id}
              title={task.title}
              minutes={task.minutes}
              done={task.status === "done"}
              acceptance={task.acceptance}
              resourceTitle={task.resource_title}
              resourceUrl={task.resource_url}
              onToggle={(checked) =>
                toggleMutation.mutate({
                  taskId: task.id,
                  status: checked ? "done" : "todo",
                })
              }
            />
          ))}
        </div>
      </Panel>

      <section className="space-y-2">
        <h2 className="font-mono text-xs font-bold uppercase tracking-wider text-ink">
          ALL WEEKS
        </h2>
        <div className="space-y-2">
          {roadmap.weeks.map((w) => {
            const isOpen = Boolean(expandedWeeks[w.week_no]);
            const doneCount = w.tasks.filter((t) => t.status === "done").length;
            return (
              <div key={w.id} className="border-2 border-ink bg-paper">
                <button
                  type="button"
                  onClick={() =>
                    setExpandedWeeks((prev) => ({
                      ...prev,
                      [w.week_no]: !prev[w.week_no],
                    }))
                  }
                  aria-expanded={isOpen}
                  className="w-full flex items-center justify-between px-4 py-3 text-left bg-surface hover:bg-paper cursor-pointer"
                >
                  <span className="flex items-center gap-2 font-mono text-xs font-bold uppercase text-ink">
                    {isOpen ? (
                      <ChevronDown className="h-4 w-4" />
                    ) : (
                      <ChevronRight className="h-4 w-4" />
                    )}
                    W{w.week_no} — {w.focus}
                  </span>
                  <span className="font-mono text-xs text-muted">
                    {doneCount}/{w.tasks.length} DONE
                  </span>
                </button>
                {isOpen ? (
                  <div className="border-t-2 border-ink p-4 space-y-3">
                    <p className="text-sm text-muted">
                      Milestone: {w.milestone}
                    </p>
                    {w.tasks.map((task) => (
                      <TaskItem
                        key={task.id}
                        id={`acc-${task.id}`}
                        title={task.title}
                        minutes={task.minutes}
                        done={task.status === "done"}
                        acceptance={task.acceptance}
                        resourceTitle={task.resource_title}
                        resourceUrl={task.resource_url}
                        onToggle={(checked) =>
                          toggleMutation.mutate({
                            taskId: task.id,
                            status: checked ? "done" : "todo",
                          })
                        }
                      />
                    ))}
                  </div>
                ) : null}
              </div>
            );
          })}
        </div>
      </section>
    </div>
  );
}

export default function RoadmapPage() {
  return (
    <Suspense fallback={<LoadingBlock label="LOADING ROADMAP..." />}>
      <RoadmapContent />
    </Suspense>
  );
}
