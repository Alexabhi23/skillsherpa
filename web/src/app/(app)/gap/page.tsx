"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useState } from "react";
import {
  Button,
  Checkbox,
  DataTable,
  EmptyState,
  Input,
  LoadingBlock,
  Panel,
  Tag,
  type DataColumn,
} from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import type { GapAnalysis, GapItem } from "@/lib/api-types";
import { skillName } from "@/lib/catalog";
import { useToastStore } from "@/lib/stores/toast-store";

export default function GapPage() {
  const router = useRouter();
  const qc = useQueryClient();
  const pushToast = useToastStore((s) => s.push);

  const [trimmedIds, setTrimmedIds] = useState<string[]>([]);
  const [hoursDraft, setHoursDraft] = useState<string | null>(null);
  const [hoursError, setHoursError] = useState<string | null>(null);

  const gapQuery = useQuery({
    queryKey: ["gap"],
    queryFn: () => api.gap.get(),
  });

  const profileQuery = useQuery({
    queryKey: ["profile"],
    queryFn: () => api.profile.get(),
    retry: false,
  });

  const defaultHours = profileQuery.data?.hours_per_week
    ? String(profileQuery.data.hours_per_week)
    : gapQuery.data
      ? String(
          Math.min(
            60,
            Math.max(
              1,
              Math.round(
                gapQuery.data.budget_hours /
                  (profileQuery.data?.target_weeks || 12)
              )
            )
          )
        )
      : "15";
  const hoursInput = hoursDraft ?? defaultHours;

  const skillsQuery = useQuery({
    queryKey: ["profile", "skills"],
    queryFn: async () => {
      try {
        return await api.profile.listSkills();
      } catch {
        return { skills: [] };
      }
    },
  });

  const trimMutation = useMutation({
    mutationFn: (ids: string[]) => api.gap.trim({ skill_ids: ids }),
    onSuccess: (data: GapAnalysis) => {
      qc.setQueryData(["gap"], data);
      pushToast("SAVED", "Gap scope updated");
    },
    onError: (err) => {
      pushToast(
        "ERROR",
        err instanceof ApiError ? err.message : "Could not trim scope"
      );
    },
  });

  const addHoursMutation = useMutation({
    mutationFn: (hours: number) =>
      api.gap.addHours({ hours_per_week: hours }),
    onSuccess: (data: GapAnalysis) => {
      qc.setQueryData(["gap"], data);
      qc.invalidateQueries({ queryKey: ["profile"] });
      pushToast("SAVED", "Weekly hour budget updated");
    },
    onError: (err) => {
      pushToast(
        "ERROR",
        err instanceof ApiError ? err.message : "Could not update hours"
      );
    },
  });

  function handleAddHours() {
    setHoursError(null);
    const parsed = Number(hoursInput);
    if (!Number.isFinite(parsed) || !Number.isInteger(parsed) || parsed < 1 || parsed > 60) {
      const msg = "Enter whole hours between 1 and 60";
      setHoursError(msg);
      pushToast("ERROR", msg);
      return;
    }
    addHoursMutation.mutate(parsed);
  }

  if (gapQuery.isLoading) {
    return <LoadingBlock label="COMPUTING SKILL GAPS..." />;
  }

  if (gapQuery.isError || !gapQuery.data) {
    return (
      <EmptyState
        title="NO ACTIVE ROLE"
        message="Choose a target career path first to calculate your skill gaps."
        actionLabel="Choose career path"
        actionHref="/careers"
      />
    );
  }

  const data = gapQuery.data;
  const strengths = (skillsQuery.data?.skills ?? []).filter(
    (s) => s.level >= 2
  );

  const columns: DataColumn<GapItem>[] = [
    {
      key: "trim",
      header: "TRIM",
      render: (r) => (
        <Checkbox
          id={`trim-${r.skill_id}`}
          checked={trimmedIds.includes(r.skill_id)}
          onChange={(c) =>
            setTrimmedIds((prev) =>
              c ? [...prev, r.skill_id] : prev.filter((id) => id !== r.skill_id)
            )
          }
        />
      ),
    },
    {
      key: "name",
      header: "SKILL",
      render: (r) => <span className="font-semibold">{r.name}</span>,
    },
    {
      key: "req",
      header: "REQUIRED",
      render: (r) => <span className="font-mono">{r.level_required}</span>,
    },
    {
      key: "cur",
      header: "CURRENT",
      render: (r) => <span className="font-mono">{r.user_level}</span>,
    },
    {
      key: "gap",
      header: "GAP",
      render: (r) => <span className="font-mono font-bold">{r.gap}</span>,
    },
    {
      key: "hours",
      header: "EST HOURS",
      align: "right",
      render: (r) => <span className="font-mono">{r.est_hours} h</span>,
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Gap analysis</h1>
          <p className="text-sm text-muted">
            Compare missing skill hours against your weekly time budget before
            generating a plan.
          </p>
        </div>
        <Button
          variant="primary"
          onClick={() => {
            const excludeQs =
              trimmedIds.length > 0
                ? `&exclude=${encodeURIComponent(trimmedIds.join(","))}`
                : "";
            router.push(`/roadmap?generate=1${excludeQs}`);
          }}
        >
          Build roadmap
        </Button>
      </div>

      {/* Feasibility banner */}
      <div
        className={[
          "border-2 p-4 flex flex-wrap items-center justify-between gap-4",
          data.feasible
            ? "border-ok bg-surface"
            : "border-warn bg-surface",
        ].join(" ")}
      >
        <div className="space-y-1">
          <Tag variant={data.feasible ? "ok" : "warn"}>
            {data.feasible ? "FEASIBLE PLAN" : "OVER BUDGET"}
          </Tag>
          <p className="text-sm font-semibold text-ink pt-1">
            Required: {data.total_gap_hours} h | Available budget:{" "}
            {data.budget_hours} h
          </p>
          {data.narrative ? (
            <p className="text-sm text-muted">{data.narrative}</p>
          ) : null}
        </div>

        <div className="flex flex-wrap items-end gap-2">
          <div className="w-36">
            <Input
              label="HOURS / WEEK"
              type="number"
              min={1}
              max={60}
              value={hoursInput}
              error={hoursError ?? undefined}
              onChange={(e) => {
                setHoursError(null);
                setHoursDraft(e.target.value);
              }}
            />
          </div>
          <Button
            variant="secondary"
            disabled={addHoursMutation.isPending}
            onClick={handleAddHours}
          >
            Add hours
          </Button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Panel title="STRENGTHS">
          {strengths.length === 0 ? (
            <p className="text-sm text-muted">
              No level 2+ skills recorded yet. Take a quiz to verify skills.
            </p>
          ) : (
            <ul className="space-y-2">
              {strengths.map((s) => (
                <li
                  key={s.skill_id}
                  className="flex items-center justify-between border border-line px-3 py-2"
                >
                  <span className="font-mono text-xs font-bold uppercase">
                    {skillName(s.skill_id)}
                  </span>
                  <span className="font-mono text-xs">LVL {s.level}/3</span>
                </li>
              ))}
            </ul>
          )}
        </Panel>

        <Panel
          title={`GAPS (${data.gaps.length})`}
          className="lg:col-span-2"
          rightSlot={
            <div className="flex flex-wrap items-center gap-2">
              {trimmedIds.length > 0 ? (
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => {
                    setTrimmedIds([]);
                    qc.invalidateQueries({ queryKey: ["gap"] });
                  }}
                >
                  Reset ({trimmedIds.length})
                </Button>
              ) : null}
              <Button
                variant="secondary"
                size="sm"
                disabled={trimmedIds.length === 0 || trimMutation.isPending}
                onClick={() => trimMutation.mutate(trimmedIds)}
              >
                Trim scope ({trimmedIds.length})
              </Button>
            </div>
          }
        >
          <DataTable
            columns={columns}
            rows={data.gaps}
            rowKey={(r) => r.skill_id}
            emptyText="No skill gaps remaining for this role."
          />
        </Panel>
      </div>
    </div>
  );
}
