"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useCallback, useState } from "react";
import { QuizRunner } from "@/components/quiz/quiz-runner";
import {
  Button,
  Checkbox,
  confidenceToTagVariant,
  DataTable,
  LoadingBlock,
  Panel,
  Tag,
  type DataColumn,
} from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import type { QuizResponse, QuizResult } from "@/lib/api-types";
import { SKILL_CATALOG, skillName } from "@/lib/catalog";
import { useToastStore } from "@/lib/stores/toast-store";

export default function QuizPage() {
  const qc = useQueryClient();
  const pushToast = useToastStore((s) => s.push);

  const [manualSkills, setManualSkills] = useState<string[] | null>(null);
  const [quizzes, setQuizzes] = useState<QuizResponse[]>([]);
  const [quizIndex, setQuizIndex] = useState(0);
  const [questionIndex, setQuestionIndex] = useState(0);
  const [pickedOption, setPickedOption] = useState<number | null>(null);
  const [answersBySkill, setAnswersBySkill] = useState<Record<string, number[]>>(
    {}
  );
  const [results, setResults] = useState<QuizResult[]>([]);
  const [stage, setStage] = useState<"pick" | "run" | "done">("pick");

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

  const claimedDefaults = (skillsQuery.data?.skills ?? [])
    .map((s) => s.skill_id)
    .slice(0, 4);
  const selectedSkills = manualSkills ?? claimedDefaults;

  const startMutation = useMutation({
    mutationFn: (ids: string[]) => api.assessment.quiz({ skill_ids: ids }),
    onSuccess: (data) => {
      if (data.length === 0) {
        pushToast("ERROR", "No questions returned");
        return;
      }
      setQuizzes(data);
      setQuizIndex(0);
      setQuestionIndex(0);
      setPickedOption(null);
      setAnswersBySkill({});
      setResults([]);
      setStage("run");
    },
    onError: (err) => {
      pushToast(
        "ERROR",
        err instanceof ApiError ? err.message : "Could not generate quiz"
      );
    },
  });

  const submitMutation = useMutation({
    mutationFn: api.assessment.submit,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["profile", "skills"] });
      qc.invalidateQueries({ queryKey: ["gap"] });
    },
  });

  const activeQuiz = quizzes[quizIndex];
  const activeQuestion = activeQuiz?.questions[questionIndex];

  const selectAnswer = useCallback(
    (optIndex: number) => {
      if (stage !== "run" || pickedOption !== null || !activeQuiz) return;
      setPickedOption(optIndex);
      setAnswersBySkill((prev) => ({
        ...prev,
        [activeQuiz.skill_id]: [
          ...(prev[activeQuiz.skill_id] ?? []),
          optIndex,
        ],
      }));
    },
    [stage, pickedOption, activeQuiz]
  );

  async function handleNext() {
    if (!activeQuiz || pickedOption === null) return;
    const nextQ = questionIndex + 1;
    if (nextQ < activeQuiz.questions.length) {
      setQuestionIndex(nextQ);
      setPickedOption(null);
      return;
    }

    const ans = answersBySkill[activeQuiz.skill_id] ?? [];
    try {
      const res = await submitMutation.mutateAsync({
        skill_id: activeQuiz.skill_id,
        answers: ans,
      });
      setResults((prev) => [...prev, res]);
    } catch (err) {
      pushToast(
        "ERROR",
        err instanceof ApiError ? err.message : "Failed to submit quiz"
      );
      return;
    }

    const nextSkill = quizIndex + 1;
    if (nextSkill < quizzes.length) {
      setQuizIndex(nextSkill);
      setQuestionIndex(0);
      setPickedOption(null);
    } else {
      pushToast("SAVED", "Quiz results saved");
      setStage("done");
    }
  }

  function toggleSkill(skillId: string, checked: boolean) {
    const base = manualSkills ?? claimedDefaults;
    if (checked) {
      if (base.length >= 4) {
        pushToast("INFO", "Select up to 4 skills per quiz");
        return;
      }
      setManualSkills([...base, skillId]);
    } else {
      setManualSkills(base.filter((id) => id !== skillId));
    }
  }

  const resultCols: DataColumn<QuizResult>[] = [
    {
      key: "skill",
      header: "SKILL",
      render: (r) => (
        <span className="font-mono font-bold">{skillName(r.skill_id)}</span>
      ),
    },
    {
      key: "score",
      header: "SCORE",
      render: (r) => <span className="font-mono">{r.score_pct}%</span>,
    },
    {
      key: "level",
      header: "NEW LEVEL",
      render: (r) => <span className="font-mono">{r.new_level} / 3</span>,
    },
    {
      key: "tag",
      header: "TAG UPGRADE",
      render: (r) => {
        const oldConf = r.old_confidence || "none";
        const newConf = r.new_confidence || r.confidence || "quizzed";
        return (
          <div className="flex items-center gap-2">
            {oldConf === "none" ? (
              <Tag variant="neutral">NONE</Tag>
            ) : (
              <Tag variant={confidenceToTagVariant(oldConf)} />
            )}
            <span className="font-mono text-xs">-&gt;</span>
            <Tag variant={confidenceToTagVariant(newConf)} />
          </div>
        );
      },
    },
  ];

  if (skillsQuery.isLoading) {
    return <LoadingBlock label="LOADING SKILLS..." />;
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Skill quiz</h1>
        <p className="text-sm text-muted">
          Verify up to 4 skills with 5 targeted questions each. Use keys A-D to
          answer.
        </p>
      </div>

      {stage === "pick" ? (
        <Panel title={`SELECT UP TO 4 SKILLS (${selectedSkills.length}/4)`}>
          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-3 mb-4">
            {SKILL_CATALOG.map((sk) => (
              <div
                key={sk.skill_id}
                className="border-2 border-ink bg-paper p-3"
              >
                <Checkbox
                  id={`quiz-${sk.skill_id}`}
                  checked={selectedSkills.includes(sk.skill_id)}
                  onChange={(c) => toggleSkill(sk.skill_id, c)}
                  label={sk.name}
                />
              </div>
            ))}
          </div>
          <Button
            variant="primary"
            disabled={selectedSkills.length === 0 || startMutation.isPending}
            onClick={() => startMutation.mutate(selectedSkills)}
          >
            {startMutation.isPending ? "Generating quiz..." : "Start quiz"}
          </Button>
        </Panel>
      ) : null}

      {stage === "run" && activeQuiz && activeQuestion ? (
        <QuizRunner
          skillId={activeQuiz.skill_id}
          question={activeQuestion}
          questionIndex={questionIndex}
          totalQuestions={activeQuiz.questions.length}
          pickedOption={pickedOption}
          isLastStep={quizIndex + 1 >= quizzes.length}
          submitting={submitMutation.isPending}
          onSelect={selectAnswer}
          onNext={handleNext}
        />
      ) : null}

      {stage === "done" ? (
        <div className="space-y-4">
          <Panel title="QUIZ RESULTS">
            <DataTable
              columns={resultCols}
              rows={results}
              rowKey={(r) => r.skill_id}
            />
          </Panel>
          <div className="flex flex-wrap gap-3">
            <Link href="/gap">
              <Button variant="primary">Inspect gap analysis</Button>
            </Link>
            <Button variant="secondary" onClick={() => setStage("pick")}>
              Retake another skill
            </Button>
          </div>
        </div>
      ) : null}
    </div>
  );
}
