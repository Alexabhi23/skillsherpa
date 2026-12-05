"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import {
  Button,
  EmptyState,
  LoadingBlock,
  Meter,
  Panel,
  Tag,
  Textarea,
} from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import type {
  AnswerFeedback,
  AnswerSubmit,
  InterviewQuestion,
} from "@/lib/api-types";
import { skillName } from "@/lib/catalog";
import { interviewAnswerSchema } from "@/lib/schemas";
import { useToastStore } from "@/lib/stores/toast-store";

export default function InterviewPage() {
  const pushToast = useToastStore((s) => s.push);
  const [activeIndex, setActiveIndex] = useState(0);
  const [drafts, setDrafts] = useState<Record<number, string>>({});
  const [answerError, setAnswerError] = useState<string | null>(null);
  const [feedbackByIndex, setFeedbackByIndex] = useState<
    Record<number, AnswerFeedback>
  >({});

  const interviewQuery = useQuery({
    queryKey: ["interview", "set"],
    queryFn: () => api.interview.getSet(),
    retry: false,
  });

  const submitMutation = useMutation({
    mutationFn: async (vars: { index: number; payload: AnswerSubmit }) => {
      const fb = await api.interview.submitAnswer(vars.payload);
      return { index: vars.index, fb };
    },
    onSuccess: ({ index, fb }) => {
      setFeedbackByIndex((prev) => ({ ...prev, [index]: fb }));
      pushToast("SAVED", `Scored ${fb.score} / 5`);
    },
    onError: (err) => {
      pushToast(
        "ERROR",
        err instanceof ApiError ? err.message : "Could not grade answer"
      );
    },
  });

  if (interviewQuery.isLoading) {
    return <LoadingBlock label="PREPARING INTERVIEW QUESTIONS..." />;
  }

  if (interviewQuery.isError) {
    return (
      <EmptyState
        title="INTERVIEW DRILL UNAVAILABLE"
        message="Choose a career path and assess your skills before running mock interviews."
        actionLabel="Choose career path"
        actionHref="/careers"
      />
    );
  }

  const questions: InterviewQuestion[] = interviewQuery.data?.questions ?? [];
  if (questions.length === 0) {
    return (
      <EmptyState
        title="NO QUESTIONS"
        message="No interview prompts were generated for your current gaps."
        actionLabel="Inspect gaps"
        actionHref="/gap"
      />
    );
  }

  const currentQ = questions[activeIndex] ?? questions[0];
  const answerText = drafts[activeIndex] ?? "";
  const currentFeedback = feedbackByIndex[activeIndex];
  const distinctSkills = Array.from(new Set(questions.map((q) => q.skill_id)));

  function handleSubmit() {
    setAnswerError(null);
    const parsed = interviewAnswerSchema.safeParse({ answer: answerText });
    if (!parsed.success) {
      setAnswerError(parsed.error.issues[0]?.message || "Invalid answer");
      return;
    }
    submitMutation.mutate({
      index: activeIndex,
      payload: {
        question: currentQ.question,
        answer: parsed.data.answer,
        skill_id: currentQ.skill_id,
      },
    });
  }

  function selectPrompt(idx: number) {
    setActiveIndex(idx);
    setAnswerError(null);
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Mock interview</h1>
        <p className="text-sm text-muted">
          Focused prompts across your 3 weakest skills. Write structured answers
          to receive rubric feedback.
        </p>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <span className="font-mono text-xs font-bold uppercase text-muted">
          FOCUS SKILLS:
        </span>
        {distinctSkills.map((sid) => (
          <Tag key={sid} variant="claimed">
            {skillName(sid)}
          </Tag>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Panel title={`PROMPTS (${questions.length})`}>
          <div className="space-y-1.5">
            {questions.map((q, idx) => {
              const scored = feedbackByIndex[idx];
              const active = idx === activeIndex;
              return (
                <button
                  key={`${q.skill_id}-${idx}`}
                  type="button"
                  onClick={() => selectPrompt(idx)}
                  className={[
                    "w-full border-2 px-3 py-2 text-left flex items-center justify-between gap-2 cursor-pointer",
                    active
                      ? "border-ink bg-ink text-paper"
                      : "border-ink bg-paper text-ink hover:bg-surface",
                  ].join(" ")}
                >
                  <span className="font-mono text-xs font-bold uppercase truncate">
                    #{idx + 1} {skillName(q.skill_id)}
                  </span>
                  {scored ? (
                    <span className="font-mono text-xs shrink-0">
                      {scored.score}/5
                    </span>
                  ) : null}
                </button>
              );
            })}
          </div>
        </Panel>

        <div className="lg:col-span-2 space-y-4">
          <Panel
            title={`QUESTION ${activeIndex + 1} / ${questions.length} — ${skillName(currentQ.skill_id).toUpperCase()}`}
          >
            <div className="space-y-4">
              <p className="text-base font-semibold text-ink">
                {currentQ.question}
              </p>

              <Textarea
                label="YOUR ANSWER"
                value={answerText}
                onChange={(e) =>
                  setDrafts((prev) => ({
                    ...prev,
                    [activeIndex]: e.target.value,
                  }))
                }
                error={answerError ?? undefined}
                placeholder="Explain the core mechanism, trade-offs, and a concrete example."
              />

              <div className="flex flex-wrap justify-between gap-2">
                <Button
                  variant="secondary"
                  disabled={activeIndex === 0}
                  onClick={() => selectPrompt(Math.max(0, activeIndex - 1))}
                >
                  Previous
                </Button>
                <div className="flex gap-2">
                  <Button
                    variant="primary"
                    disabled={submitMutation.isPending}
                    onClick={handleSubmit}
                  >
                    {submitMutation.isPending
                      ? "Evaluating..."
                      : "Submit answer"}
                  </Button>
                  <Button
                    variant="secondary"
                    disabled={activeIndex >= questions.length - 1}
                    onClick={() =>
                      selectPrompt(
                        Math.min(questions.length - 1, activeIndex + 1)
                      )
                    }
                  >
                    Next
                  </Button>
                </div>
              </div>
            </div>
          </Panel>

          {currentFeedback ? (
            <Panel title={`FEEDBACK — ${currentFeedback.score} / 5`}>
              <div className="space-y-4">
                <Meter
                  value={currentFeedback.score}
                  max={5}
                  label="RUBRIC SCORE"
                  tone={currentFeedback.score >= 4 ? "ok" : "accent"}
                />
                <div className="border-t border-line pt-3 space-y-2 text-sm">
                  <p>
                    <span className="font-mono text-xs font-bold uppercase text-ok mr-2">
                      STRENGTHS:
                    </span>
                    {currentFeedback.strengths}
                  </p>
                  <p>
                    <span className="font-mono text-xs font-bold uppercase text-warn mr-2">
                      IMPROVE:
                    </span>
                    {currentFeedback.improve}
                  </p>
                  <div className="border-2 border-ink bg-surface p-3">
                    <p className="font-mono text-xs font-bold uppercase text-ink mb-1">
                      MODEL OUTLINE
                    </p>
                    <p className="text-sm text-ink">
                      {currentFeedback.model_outline}
                    </p>
                  </div>
                </div>
              </div>
            </Panel>
          ) : null}
        </div>
      </div>
    </div>
  );
}
