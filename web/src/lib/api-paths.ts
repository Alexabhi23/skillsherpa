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

export interface paths {
  "/api/auth/signup": {
    post: {
      requestBody: { content: { "application/json": SignupRequest } };
      responses: { 201: { content: { "application/json": AuthResponse } } };
    };
  };
  "/api/auth/login": {
    post: {
      requestBody: { content: { "application/json": LoginRequest } };
      responses: { 200: { content: { "application/json": AuthResponse } } };
    };
  };
  "/api/auth/logout": {
    post: {
      responses: { 200: { content: { "application/json": { message: string } } } };
    };
  };
  "/api/auth/me": {
    get: {
      responses: { 200: { content: { "application/json": UserResponse } } };
    };
  };
  "/api/auth/neon-exchange": {
    post: {
      responses: { 200: { content: { "application/json": AuthResponse } } };
    };
  };
  "/api/profile/": {
    get: { responses: { 200: { content: { "application/json": ProfileResponse } } } };
    put: {
      requestBody: { content: { "application/json": ProfileUpdate } };
      responses: { 200: { content: { "application/json": ProfileResponse } } };
    };
  };
  "/api/profile/skills": {
    get: { responses: { 200: { content: { "application/json": SkillListResponse } } } };
    put: {
      requestBody: { content: { "application/json": SkillClaim[] } };
      responses: { 200: { content: { "application/json": SkillListResponse } } };
    };
  };
  "/api/careers/": {
    get: { responses: { 200: { content: { "application/json": CareerListResponse } } } };
  };
  "/api/careers/choose": {
    post: {
      requestBody: { content: { "application/json": RoleChoiceRequest } };
      responses: { 200: { content: { "application/json": RoleChoiceResponse } } };
    };
  };
  "/api/careers/compare": {
    get: {
      parameters: { query: { ids: string } };
      responses: { 200: { content: { "application/json": { roles: RoleInfo[] } } } };
    };
  };
  "/api/assessment/quiz": {
    post: {
      requestBody: { content: { "application/json": QuizRequest } };
      responses: { 200: { content: { "application/json": QuizResponse[] } } };
    };
  };
  "/api/assessment/submit": {
    post: {
      requestBody: { content: { "application/json": QuizSubmitRequest } };
      responses: { 200: { content: { "application/json": QuizResult } } };
    };
  };
  "/api/gap/": {
    get: { responses: { 200: { content: { "application/json": GapAnalysis } } } };
  };
  "/api/gap/trim": {
    post: {
      requestBody: { content: { "application/json": TrimRequest } };
      responses: { 200: { content: { "application/json": GapAnalysis } } };
    };
  };
  "/api/gap/add-hours": {
    post: {
      requestBody: { content: { "application/json": AddHoursRequest } };
      responses: { 200: { content: { "application/json": GapAnalysis } } };
    };
  };
  "/api/roadmap/": {
    get: { responses: { 200: { content: { "application/json": RoadmapResponse } } } };
  };
  "/api/roadmap/generate": {
    post: {
      parameters?: { query?: { exclude?: string } };
      responses: { 200: { content: { "application/json": RoadmapResponse } } };
    };
  };
  "/api/roadmap/stream": {
    get: {
      parameters: { query?: { generate?: number; exclude?: string } };
      responses: { 200: { content: { "text/event-stream": string } } };
    };
  };
  "/api/roadmap/replan": {
    post: {
      responses: { 200: { content: { "application/json": ReplanPreview } } };
    };
  };
  "/api/roadmap/replan/accept": {
    post: {
      requestBody?: {
        content: {
          "application/json": {
            hours_per_week?: number | null;
            target_weeks?: number | null;
          };
        };
      };
      responses: { 200: { content: { "application/json": RoadmapResponse } } };
    };
  };
  "/api/dashboard/": {
    get: { responses: { 200: { content: { "application/json": DashboardResponse } } } };
  };
  "/api/dashboard/task": {
    post: {
      requestBody: { content: { "application/json": TaskToggleRequest } };
      responses: { 200: { content: { "application/json": { task_id: string; status: string } } } };
    };
  };
  "/api/projects/": {
    get: { responses: { 200: { content: { "application/json": ProjectListResponse } } } };
  };
  "/api/projects/{project_id}": {
    put: {
      parameters: { path: { project_id: string } };
      requestBody: { content: { "application/json": ProjectUpdateRequest } };
      responses: { 200: { content: { "application/json": ProjectInfo } } };
    };
    patch: {
      parameters: { path: { project_id: string } };
      requestBody: { content: { "application/json": ProjectUpdateRequest } };
      responses: { 200: { content: { "application/json": ProjectInfo } } };
    };
  };
  "/api/interview/": {
    get: { responses: { 200: { content: { "application/json": InterviewSet } } } };
  };
  "/api/interview/generate": {
    post: {
      requestBody?: {
        content: {
          "application/json": {
            role_id?: string | null;
            skill_ids?: string[] | null;
          };
        };
      };
      responses: { 200: { content: { "application/json": InterviewSet } } };
    };
  };
  "/api/interview/answer": {
    post: {
      requestBody: { content: { "application/json": AnswerSubmit } };
      responses: { 200: { content: { "application/json": AnswerFeedback } } };
    };
  };
  "/api/interview/history": {
    get: {
      responses: {
        200: {
          content: {
            "application/json": Array<{
              id: string;
              skill_id: string;
              question: string;
              answer: string;
              feedback: Record<string, unknown>;
              created_at: string;
            }>;
          };
        };
      };
    };
  };
  "/api/insights/": {
    get: { responses: { 200: { content: { "application/json": InsightsResponse } } } };
  };
  "/api/events/": {
    post: {
      requestBody: { content: { "application/json": EventCreate } };
      responses: { 200: { content: { "application/json": Record<string, unknown> } } };
    };
  };
}
