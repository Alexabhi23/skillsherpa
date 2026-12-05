"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import {
  Button,
  EmptyState,
  Input,
  LoadingBlock,
  Panel,
  Tag,
} from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import type { ProjectInfo } from "@/lib/api-types";
import { skillName } from "@/lib/catalog";
import { repoUrlSchema } from "@/lib/schemas";
import { useToastStore } from "@/lib/stores/toast-store";

const COLUMNS = [
  { key: "not_started", label: "NOT STARTED" },
  { key: "in_progress", label: "IN PROGRESS" },
  { key: "done", label: "DONE" },
] as const;

export default function ProjectsPage() {
  const qc = useQueryClient();
  const pushToast = useToastStore((s) => s.push);
  const [repoDrafts, setRepoDrafts] = useState<Record<string, string>>({});
  const [pendingProjectId, setPendingProjectId] = useState<string | null>(null);

  const projectsQuery = useQuery({
    queryKey: ["projects"],
    queryFn: () => api.projects.list(),
    retry: false,
  });

  const updateMutation = useMutation({
    mutationFn: (vars: {
      id: string;
      status?: string;
      repo_url?: string;
    }) => {
      setPendingProjectId(vars.id);
      return api.projects.update(vars.id, {
        status: vars.status,
        repo_url: vars.repo_url,
      });
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["projects"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
      pushToast("SAVED", "Project updated");
    },
    onError: (err) => {
      pushToast(
        "ERROR",
        err instanceof ApiError ? err.message : "Could not update project"
      );
    },
    onSettled: () => {
      setPendingProjectId(null);
    },
  });

  if (projectsQuery.isLoading) {
    return <LoadingBlock label="LOADING PORTFOLIO PROJECTS..." />;
  }

  if (projectsQuery.isError) {
    return (
      <EmptyState
        title="PROJECTS UNAVAILABLE"
        message="Choose a career path first to unlock role-specific portfolio projects."
        actionLabel="Choose career path"
        actionHref="/careers"
      />
    );
  }

  const projects = projectsQuery.data?.projects ?? [];
  if (projects.length === 0) {
    return (
      <EmptyState
        title="NO PROJECTS"
        message="No projects found for your active career path."
        actionLabel="View careers"
        actionHref="/careers"
      />
    );
  }

  function handleSaveRepo(proj: ProjectInfo) {
    const val = repoDrafts[proj.id] ?? proj.repo_url ?? "";
    const parsed = repoUrlSchema.safeParse({ repo_url: val });
    if (!parsed.success) {
      pushToast(
        "ERROR",
        parsed.error.issues[0]?.message || "Invalid repository URL"
      );
      return;
    }
    updateMutation.mutate({ id: proj.id, repo_url: parsed.data.repo_url });
  }

  function handleMoveStatus(proj: ProjectInfo, nextStatus: string) {
    const hasDraft =
      proj.id in repoDrafts &&
      repoDrafts[proj.id] !== (proj.repo_url ?? "");
    if (hasDraft) {
      const parsed = repoUrlSchema.safeParse({ repo_url: repoDrafts[proj.id] });
      if (!parsed.success) {
        pushToast(
          "ERROR",
          parsed.error.issues[0]?.message || "Invalid repository URL"
        );
        return;
      }
      updateMutation.mutate({
        id: proj.id,
        status: nextStatus,
        repo_url: parsed.data.repo_url,
      });
      return;
    }
    updateMutation.mutate({
      id: proj.id,
      status: nextStatus,
    });
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Portfolio projects</h1>
        <p className="text-sm text-muted">
          Ship role-relevant builds and attach repository URLs to upgrade
          skills to PROVEN.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 items-start">
        {COLUMNS.map((col) => {
          const colProjects = projects.filter((p) => p.status === col.key);
          return (
            <Panel
              key={col.key}
              title={`${col.label} (${colProjects.length})`}
              bodyClassName="p-3 space-y-3 bg-surface min-h-[260px]"
            >
              {colProjects.length === 0 ? (
                <p className="font-mono text-xs text-muted p-2">
                  No projects in {col.label}.
                </p>
              ) : (
                colProjects.map((proj) => {
                  const repoVal =
                    repoDrafts[proj.id] ?? proj.repo_url ?? "";
                  const isCardPending =
                    updateMutation.isPending && pendingProjectId === proj.id;
                  return (
                    <article
                      key={proj.id}
                      className="border-2 border-ink bg-paper p-3 space-y-3"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <h3 className="text-sm font-bold text-ink">
                          {proj.name}
                        </h3>
                        <Tag
                          variant={
                            proj.status === "done" ? "proven" : "claimed"
                          }
                        >
                          {proj.level}
                        </Tag>
                      </div>

                      <p className="text-xs text-muted">{proj.description}</p>

                      {proj.skills_used.length > 0 ? (
                        <div className="flex flex-wrap gap-1.5">
                          {proj.skills_used.map((sid) => (
                            <Tag key={sid} variant="neutral">
                              {skillName(sid)}
                            </Tag>
                          ))}
                        </div>
                      ) : null}

                      {proj.acceptance_checklist.length > 0 ? (
                        <div className="border-t border-line pt-2">
                          <p className="font-mono text-[11px] font-bold uppercase text-ink mb-1">
                            ACCEPTANCE CHECKLIST
                          </p>
                          <ul className="list-disc pl-4 space-y-1 text-xs text-ink">
                            {proj.acceptance_checklist.map((c, idx) => (
                              <li key={idx}>{c}</li>
                            ))}
                          </ul>
                        </div>
                      ) : null}

                      <div className="space-y-2 pt-1">
                        <Input
                          id={`repo-url-${proj.id}`}
                          label="REPO URL"
                          placeholder="https://github.com/user/repo"
                          value={repoVal}
                          onChange={(e) =>
                            setRepoDrafts((prev) => ({
                              ...prev,
                              [proj.id]: e.target.value,
                            }))
                          }
                        />
                        <div className="flex flex-wrap gap-1.5">
                          <Button
                            size="sm"
                            variant="secondary"
                            disabled={isCardPending}
                            onClick={() => handleSaveRepo(proj)}
                          >
                            Save URL
                          </Button>
                          {COLUMNS.filter((c) => c.key !== proj.status).map(
                            (target) => (
                              <Button
                                key={target.key}
                                size="sm"
                                variant={
                                  target.key === "done"
                                    ? "primary"
                                    : "secondary"
                                }
                                disabled={isCardPending}
                                onClick={() =>
                                  handleMoveStatus(proj, target.key)
                                }
                              >
                                Move: {target.label}
                              </Button>
                            )
                          )}
                        </div>
                      </div>
                    </article>
                  );
                })
              )}
            </Panel>
          );
        })}
      </div>
    </div>
  );
}
