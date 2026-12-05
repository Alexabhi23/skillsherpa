import createClient from "openapi-fetch";
import type {
  AddHoursRequest,
  AnswerFeedback,
  AnswerSubmit,
  AuthResponse,
  CareerListResponse,
  DashboardResponse,
  EventCreate,
  GapAnalysis,
  InsightsResponse,
  InterviewSet,
  LoginRequest,
  paths,
  ProfileResponse,
  ProfileUpdate,
  ProjectInfo,
  ProjectListResponse,
  ProjectUpdateRequest,
  QuizRequest,
  QuizResponse,
  QuizResult,
  QuizSubmitRequest,
  ReplanPreview,
  RoadmapResponse,
  RoleChoiceRequest,
  RoleChoiceResponse,
  RoleInfo,
  SignupRequest,
  SkillClaim,
  SkillListResponse,
  TaskToggleRequest,
  TrimRequest,
  UserResponse,
} from "./api-types";

export const apiClient = createClient<paths>({
  baseUrl: "",
  credentials: "include",
});

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function requestJson<T>(
  input: string,
  init?: RequestInit
): Promise<T> {
  const res = await fetch(input, {
    ...init,
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const payload = (await res.json()) as { detail?: string; message?: string };
      detail = payload.detail || payload.message || detail;
    } catch {
      // keep fallback detail
    }
    if (
      res.status === 401 &&
      typeof window !== "undefined" &&
      input !== "/api/auth/me" &&
      !input.startsWith("/api/auth/")
    ) {
      const path = window.location.pathname;
      if (
        path !== "/" &&
        !path.startsWith("/login") &&
        !path.startsWith("/signup") &&
        !path.startsWith("/styleguide")
      ) {
        const next = `${path}${window.location.search}`;
        window.location.replace(`/login?next=${encodeURIComponent(next)}`);
      }
    }
    throw new ApiError(res.status, detail);
  }

  return (await res.json()) as T;
}

export const api = {
  auth: {
    signup: (body: SignupRequest) =>
      requestJson<AuthResponse>("/api/auth/signup", {
        method: "POST",
        body: JSON.stringify(body),
      }),
    login: (body: LoginRequest) =>
      requestJson<AuthResponse>("/api/auth/login", {
        method: "POST",
        body: JSON.stringify(body),
      }),
    logout: () =>
      requestJson<{ message: string }>("/api/auth/logout", {
        method: "POST",
      }),
    me: () => requestJson<UserResponse>("/api/auth/me"),
  },
  profile: {
    get: () => requestJson<ProfileResponse>("/api/profile"),
    update: (body: ProfileUpdate) =>
      requestJson<ProfileResponse>("/api/profile", {
        method: "PUT",
        body: JSON.stringify(body),
      }),
    listSkills: () => requestJson<SkillListResponse>("/api/profile/skills"),
    saveSkills: (skills: SkillClaim[]) =>
      requestJson<SkillListResponse>("/api/profile/skills", {
        method: "PUT",
        body: JSON.stringify(skills),
      }),
  },
  careers: {
    list: () => requestJson<CareerListResponse>("/api/careers"),
    choose: (body: RoleChoiceRequest) =>
      requestJson<RoleChoiceResponse>("/api/careers/choose", {
        method: "POST",
        body: JSON.stringify(body),
      }),
    compare: (ids: string[]) =>
      requestJson<{ roles: RoleInfo[] }>(
        `/api/careers/compare?ids=${encodeURIComponent(ids.join(","))}`
      ),
  },
  assessment: {
    quiz: (body: QuizRequest) =>
      requestJson<QuizResponse[]>("/api/assessment/quiz", {
        method: "POST",
        body: JSON.stringify(body),
      }),
    submit: (body: QuizSubmitRequest) =>
      requestJson<QuizResult>("/api/assessment/submit", {
        method: "POST",
        body: JSON.stringify(body),
      }),
  },
  gap: {
    get: () => requestJson<GapAnalysis>("/api/gap"),
    trim: (body: TrimRequest) =>
      requestJson<GapAnalysis>("/api/gap/trim", {
        method: "POST",
        body: JSON.stringify(body),
      }),
    addHours: (body: AddHoursRequest) =>
      requestJson<GapAnalysis>("/api/gap/add-hours", {
        method: "POST",
        body: JSON.stringify(body),
      }),
  },
  roadmap: {
    get: () => requestJson<RoadmapResponse>("/api/roadmap"),
    generate: (excludeIds?: string[]) => {
      const qs =
        excludeIds && excludeIds.length > 0
          ? `?exclude=${encodeURIComponent(excludeIds.join(","))}`
          : "";
      return requestJson<RoadmapResponse>(`/api/roadmap/generate${qs}`, {
        method: "POST",
      });
    },
    replan: () =>
      requestJson<ReplanPreview>("/api/roadmap/replan", {
        method: "POST",
      }),
    acceptReplan: (body?: { hours_per_week?: number; target_weeks?: number }) =>
      requestJson<RoadmapResponse>("/api/roadmap/replan/accept", {
        method: "POST",
        ...(body ? { body: JSON.stringify(body) } : {}),
      }),
  },
  dashboard: {
    get: () => requestJson<DashboardResponse>("/api/dashboard"),
    toggleTask: (body: TaskToggleRequest) =>
      requestJson<{ task_id: string; status: string }>("/api/dashboard/task", {
        method: "POST",
        body: JSON.stringify(body),
      }),
  },
  projects: {
    list: () => requestJson<ProjectListResponse>("/api/projects"),
    update: (projectId: string, body: ProjectUpdateRequest) =>
      requestJson<ProjectInfo>(`/api/projects/${encodeURIComponent(projectId)}`, {
        method: "PATCH",
        body: JSON.stringify(body),
      }),
  },
  interview: {
    getSet: () => requestJson<InterviewSet>("/api/interview"),
    submitAnswer: (body: AnswerSubmit) =>
      requestJson<AnswerFeedback>("/api/interview/answer", {
        method: "POST",
        body: JSON.stringify(body),
      }),
  },
  insights: {
    get: () => requestJson<InsightsResponse>("/api/insights"),
  },
  events: {
    track: (body: EventCreate) =>
      requestJson<Record<string, unknown>>("/api/events", {
        method: "POST",
        body: JSON.stringify(body),
      }),
  },
};
