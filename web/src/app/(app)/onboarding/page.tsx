"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useState } from "react";
import {
  StepGoal,
  StepInterests,
  StepProfile,
  StepSkills,
} from "@/components/onboarding/step-forms";
import { Button, LoadingBlock, Panel, Stepper } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import type { ProfileResponse, SkillResponse } from "@/lib/api-types";
import { EDUCATION_OPTIONS, GOAL_ROLE_OPTIONS } from "@/lib/catalog";
import {
  onboardingGoalSchema,
  onboardingProfileSchema,
} from "@/lib/schemas";
import { useToastStore } from "@/lib/stores/toast-store";

function OnboardingWizard({
  initialProfile,
  initialSkills,
}: {
  initialProfile?: ProfileResponse;
  initialSkills: SkillResponse[];
}) {
  const router = useRouter();
  const qc = useQueryClient();
  const pushToast = useToastStore((s) => s.push);

  const initialStep =
    initialProfile &&
    initialProfile.onboarding_step >= 1 &&
    initialProfile.onboarding_step < 4
      ? initialProfile.onboarding_step + 1
      : 1;

  const initialSkillMap: Record<string, number> = {};
  for (const s of initialSkills) {
    initialSkillMap[s.skill_id] = s.level;
  }

  const [step, setStep] = useState(initialStep);
  const [education, setEducation] = useState(
    initialProfile?.education || EDUCATION_OPTIONS[0]
  );
  const [branch, setBranch] = useState(initialProfile?.branch || "");
  const [year, setYear] = useState(
    initialProfile?.year ? String(initialProfile.year) : "3"
  );
  const [skillLevels, setSkillLevels] =
    useState<Record<string, number>>(initialSkillMap);
  const [interests, setInterests] = useState<string[]>(
    initialProfile?.interests || []
  );
  const [goalRole, setGoalRole] = useState(
    initialProfile?.goal_role &&
      GOAL_ROLE_OPTIONS.some((r) => r.id === initialProfile.goal_role)
      ? initialProfile.goal_role
      : "fullstack-dev"
  );
  const [hoursPerWeek, setHoursPerWeek] = useState(
    initialProfile?.hours_per_week
      ? String(initialProfile.hours_per_week)
      : "10"
  );
  const [targetWeeks, setTargetWeeks] = useState(
    initialProfile?.target_weeks ? String(initialProfile.target_weeks) : "12"
  );
  const [fieldError, setFieldError] = useState<string | null>(null);

  const saveProfile = useMutation({
    mutationFn: api.profile.update,
    onSuccess: (data) => qc.setQueryData(["profile"], data),
  });

  const saveSkills = useMutation({
    mutationFn: api.profile.saveSkills,
    onSuccess: (data) => qc.setQueryData(["profile", "skills"], data),
  });

  async function handleStep1() {
    setFieldError(null);
    const parsed = onboardingProfileSchema.safeParse({
      education,
      branch,
      year,
    });
    if (!parsed.success) {
      setFieldError(parsed.error.issues[0]?.message || "Invalid profile");
      return;
    }
    try {
      await saveProfile.mutateAsync({ ...parsed.data, onboarding_step: 1 });
      pushToast("SAVED", "Profile saved");
      setStep(2);
    } catch (err) {
      pushToast("ERROR", err instanceof ApiError ? err.message : "Save failed");
    }
  }

  async function handleStep2() {
    setFieldError(null);
    const claims = Object.entries(skillLevels).map(([skill_id, level]) => ({
      skill_id,
      level,
    }));
    try {
      await saveSkills.mutateAsync(claims);
      await saveProfile.mutateAsync({ onboarding_step: 2 });
      pushToast("SAVED", "Skill claims saved");
      setStep(3);
    } catch (err) {
      pushToast("ERROR", err instanceof ApiError ? err.message : "Save failed");
    }
  }

  async function handleStep3() {
    setFieldError(null);
    if (interests.length === 0) {
      setFieldError("Select at least one area of interest");
      return;
    }
    try {
      await saveProfile.mutateAsync({ interests, onboarding_step: 3 });
      pushToast("SAVED", "Interests saved");
      setStep(4);
    } catch (err) {
      pushToast("ERROR", err instanceof ApiError ? err.message : "Save failed");
    }
  }

  async function handleStep4() {
    setFieldError(null);
    const parsed = onboardingGoalSchema.safeParse({
      goal_role: goalRole,
      hours_per_week: hoursPerWeek,
      target_weeks: targetWeeks,
    });
    if (!parsed.success) {
      setFieldError(parsed.error.issues[0]?.message || "Invalid goal settings");
      return;
    }
    try {
      await saveProfile.mutateAsync({ ...parsed.data, onboarding_step: 4 });
      pushToast("SAVED", "Goal saved");
      router.push("/careers");
    } catch (err) {
      pushToast("ERROR", err instanceof ApiError ? err.message : "Save failed");
    }
  }

  const busy = saveProfile.isPending || saveSkills.isPending;

  return (
    <div className="space-y-6">
      <div className="space-y-2">
        <h1 className="text-2xl font-bold tracking-tight">Onboarding</h1>
        <p className="text-sm text-muted">
          Set your background, baseline skill claims, and weekly hour budget.
        </p>
      </div>

      <Stepper
        currentStep={step}
        onStepClick={(target) => {
          if (target <= step) {
            setFieldError(null);
            setStep(target);
          }
        }}
      />

      {fieldError ? (
        <div className="border-2 border-bad bg-surface p-3 font-mono text-xs font-bold text-bad">
          ERROR: {fieldError}
        </div>
      ) : null}

      {step === 1 ? (
        <StepProfile
          education={education}
          branch={branch}
          year={year}
          busy={busy}
          onEducationChange={setEducation}
          onBranchChange={setBranch}
          onYearChange={setYear}
          onNext={handleStep1}
        />
      ) : null}

      {step === 2 ? (
        <StepSkills
          skillLevels={skillLevels}
          busy={busy}
          onSetLevel={(id, lvl) =>
            setSkillLevels((prev) => ({ ...prev, [id]: lvl }))
          }
          onBack={() => {
            setFieldError(null);
            setStep(1);
          }}
          onNext={handleStep2}
        />
      ) : null}

      {step === 3 ? (
        <StepInterests
          interests={interests}
          busy={busy}
          onToggle={(item, next) =>
            setInterests((prev) =>
              next ? [...prev, item] : prev.filter((x) => x !== item)
            )
          }
          onBack={() => {
            setFieldError(null);
            setStep(2);
          }}
          onNext={handleStep3}
        />
      ) : null}

      {step === 4 ? (
        <StepGoal
          goalRole={goalRole}
          hoursPerWeek={hoursPerWeek}
          targetWeeks={targetWeeks}
          busy={busy}
          onGoalRoleChange={setGoalRole}
          onHoursChange={setHoursPerWeek}
          onWeeksChange={setTargetWeeks}
          onBack={() => {
            setFieldError(null);
            setStep(3);
          }}
          onFinish={handleStep4}
        />
      ) : null}
    </div>
  );
}

export default function OnboardingPage() {
  const profileQuery = useQuery({
    queryKey: ["profile"],
    queryFn: () => api.profile.get(),
  });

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

  if (profileQuery.isLoading || skillsQuery.isLoading) {
    return <LoadingBlock label="LOADING PROFILE..." />;
  }

  if (profileQuery.isError) {
    return (
      <Panel title="PROFILE LOAD ERROR">
        <div className="space-y-4">
          <p className="font-mono text-xs font-bold text-bad">
            ERROR:{" "}
            {profileQuery.error instanceof ApiError
              ? profileQuery.error.message
              : "Could not load your profile."}
          </p>
          <Button
            variant="primary"
            onClick={() => {
              profileQuery.refetch();
              skillsQuery.refetch();
            }}
          >
            Retry
          </Button>
        </div>
      </Panel>
    );
  }

  return (
    <OnboardingWizard
      initialProfile={profileQuery.data}
      initialSkills={skillsQuery.data?.skills ?? []}
    />
  );
}
