"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useState } from "react";
import {
  Button,
  Checkbox,
  DataTable,
  EmptyState,
  LoadingBlock,
  Meter,
  Panel,
  Tag,
  type DataColumn,
} from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import type { RoleInfo } from "@/lib/api-types";
import { useToastStore } from "@/lib/stores/toast-store";

interface CompareRow {
  metric: string;
  left: string;
  right: string;
}

export default function CareersPage() {
  const router = useRouter();
  const qc = useQueryClient();
  const pushToast = useToastStore((s) => s.push);
  const [compareIds, setCompareIds] = useState<string[]>([]);

  const careersQuery = useQuery({
    queryKey: ["careers"],
    queryFn: () => api.careers.list(),
  });

  const compareQuery = useQuery({
    queryKey: ["careers", "compare", compareIds.join(",")],
    queryFn: () => api.careers.compare(compareIds),
    enabled: compareIds.length === 2,
  });

  const chooseMutation = useMutation({
    mutationFn: (roleId: string) => api.careers.choose({ role_id: roleId }),
    onSuccess: (res) => {
      qc.invalidateQueries({ queryKey: ["profile"] });
      qc.invalidateQueries({ queryKey: ["roadmap"] });
      qc.invalidateQueries({ queryKey: ["interview"] });
      qc.invalidateQueries({ queryKey: ["gap"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
      pushToast("SAVED", `Selected ${res.role_id}`);
      router.push("/quiz");
    },
    onError: (err) => {
      pushToast(
        "ERROR",
        err instanceof ApiError ? err.message : "Could not select role"
      );
    },
  });

  function toggleCompare(roleId: string, checked: boolean) {
    setCompareIds((prev) => {
      if (checked) {
        const next = prev.filter((id) => id !== roleId);
        return [...next, roleId].slice(-2);
      }
      return prev.filter((id) => id !== roleId);
    });
  }

  if (careersQuery.isLoading) {
    return <LoadingBlock label="RANKING CAREER ROLES..." />;
  }

  if (careersQuery.isError) {
    const isNotFound =
      careersQuery.error instanceof ApiError &&
      careersQuery.error.status === 404;
    if (isNotFound) {
      return (
        <EmptyState
          title="PROFILE REQUIRED"
          message="Complete your profile first so roles can be scored against your skills."
          actionLabel="Go to onboarding"
          actionHref="/onboarding"
        />
      );
    }
    return (
      <EmptyState
        title="CAREER MATCHES UNAVAILABLE"
        message={
          careersQuery.error instanceof ApiError
            ? careersQuery.error.message
            : "Could not load career matches right now."
        }
        actionLabel="Retry"
        onAction={() => careersQuery.refetch()}
      />
    );
  }

  const roles = careersQuery.data?.roles ?? [];
  if (roles.length === 0) {
    return (
      <EmptyState
        title="NO ROLES"
        message="No career matches found for your current profile."
        actionLabel="Edit profile"
        actionHref="/onboarding"
      />
    );
  }

  const comparedRoles: RoleInfo[] = compareQuery.data?.roles ?? [];
  const compareRows: CompareRow[] =
    comparedRoles.length === 2
      ? [
          {
            metric: "MATCH SCORE",
            left: `${comparedRoles[0].match_pct}%`,
            right: `${comparedRoles[1].match_pct}%`,
          },
          {
            metric: "REQUIRED SKILLS",
            left: String(comparedRoles[0].skills.length),
            right: String(comparedRoles[1].skills.length),
          },
          {
            metric: "TOP GAPS",
            left:
              comparedRoles[0].skills
                .filter((s) => s.user_level < s.level_required)
                .map((s) => s.name)
                .join(", ") || "None",
            right:
              comparedRoles[1].skills
                .filter((s) => s.user_level < s.level_required)
                .map((s) => s.name)
                .join(", ") || "None",
          },
          {
            metric: "SUMMARY",
            left: comparedRoles[0].summary,
            right: comparedRoles[1].summary,
          },
        ]
      : [];

  const compareCols: DataColumn<CompareRow>[] =
    comparedRoles.length === 2
      ? [
          {
            key: "metric",
            header: "METRIC",
            render: (r) => <span className="font-mono font-bold">{r.metric}</span>,
          },
          {
            key: "left",
            header: comparedRoles[0].name.toUpperCase(),
            render: (r) => r.left,
          },
          {
            key: "right",
            header: comparedRoles[1].name.toUpperCase(),
            render: (r) => r.right,
          },
        ]
      : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Career matches</h1>
          <p className="text-sm text-muted">
            Select up to two roles to compare side by side, or choose your
            active path.
          </p>
        </div>
        {compareIds.length > 0 ? (
          <Button
            variant="secondary"
            size="sm"
            onClick={() => setCompareIds([])}
          >
            Clear compare ({compareIds.length}/2)
          </Button>
        ) : null}
      </div>

      {compareIds.length === 2 ? (
        <Panel title="ROLE COMPARISON">
          {compareQuery.isLoading ? (
            <LoadingBlock label="COMPARING ROLES..." />
          ) : compareQuery.isError ? (
            <div className="space-y-3">
              <p className="font-mono text-xs font-bold text-bad">
                ERROR:{" "}
                {compareQuery.error instanceof ApiError
                  ? compareQuery.error.message
                  : "Could not compare selected roles."}
              </p>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => compareQuery.refetch()}
              >
                Retry compare
              </Button>
            </div>
          ) : comparedRoles.length === 2 ? (
            <DataTable
              columns={compareCols}
              rows={compareRows}
              rowKey={(r) => r.metric}
            />
          ) : null}
        </Panel>
      ) : null}

      <div className="space-y-4">
        {roles.map((role, index) => {
          const isCompared = compareIds.includes(role.id);
          return (
            <Panel
              key={role.id}
              title={`#${index + 1} ${role.name.toUpperCase()}`}
              rightSlot={
                <Checkbox
                  id={`cmp-${role.id}`}
                  checked={isCompared}
                  onChange={(c) => toggleCompare(role.id, c)}
                  label="Compare"
                />
              }
            >
              <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                <div className="md:col-span-2 space-y-4">
                  <p className="text-sm text-ink">{role.summary}</p>

                  {role.why_this_fits ? (
                    <div className="border-2 border-ink bg-surface p-3 space-y-1">
                      <p className="font-mono text-xs font-bold uppercase text-ink">
                        WHY THIS ROLE
                      </p>
                      <p className="text-sm text-ink">{role.why_this_fits}</p>
                      {role.first_step ? (
                        <p className="font-mono text-xs text-muted pt-1">
                          FIRST STEP: {role.first_step}
                        </p>
                      ) : null}
                    </div>
                  ) : null}

                  <div className="flex flex-wrap gap-2">
                    {role.skills.map((sk) => {
                      const met = sk.user_level >= sk.level_required;
                      return (
                        <Tag
                          key={sk.skill_id}
                          variant={met ? "quizzed" : "claimed"}
                        >
                          {sk.name} {sk.user_level}/{sk.level_required}
                        </Tag>
                      );
                    })}
                  </div>
                </div>

                <div className="flex flex-col justify-between gap-4 border-t-2 md:border-t-0 md:border-l-2 border-ink pt-4 md:pt-0 md:pl-6">
                  <Meter
                    label="MATCH SCORE"
                    value={role.match_pct}
                    tone={role.match_pct >= 70 ? "ok" : "accent"}
                  />
                  <Button
                    variant="primary"
                    fullWidth
                    disabled={chooseMutation.isPending}
                    onClick={() => chooseMutation.mutate(role.id)}
                  >
                    Choose path
                  </Button>
                </div>
              </div>
            </Panel>
          );
        })}
      </div>
    </div>
  );
}
