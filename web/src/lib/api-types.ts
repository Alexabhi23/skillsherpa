import type { paths as ApiPaths } from "./api-paths";

export type paths = ApiPaths;

export interface UserResponse {
  id: string;
  email: string;
  created_at: string;
}

export interface AuthResponse {
  user: UserResponse;
  message: string;
}

export interface SignupRequest {
  email: string;
  password: string;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface ProfileUpdate {
  education?: string | null;
  branch?: string | null;
  year?: number | null;
  interests?: string[] | null;
  goal_role?: string | null;
  hours_per_week?: number | null;
  target_weeks?: number | null;
  onboarding_step?: number | null;
}

export interface ProfileResponse {
  user_id: string;
  education: string | null;
  branch: string | null;
  year: number | null;
  interests: string[];
  goal_role: string | null;
  hours_per_week: number;
  target_weeks: number;
  onboarding_step: number;
}

export interface SkillClaim {
  skill_id: string;
  level: number;
}

export interface SkillResponse {
  skill_id: string;
  level: number;
  confidence: "claimed" | "quizzed" | "proven" | string;
  updated_at: string;
}

export interface SkillListResponse {
  skills: SkillResponse[];
}

export interface RoleSkillInfo {
  skill_id: string;
  name: string;
  weight: number;
  level_required: number;
  user_level: number;
}

export interface RoleInfo {
  id: string;
  name: string;
  summary: string;
  match_pct: number;
  why_this_fits: string;
  first_step: string;
  skills: RoleSkillInfo[];
}

export interface CareerListResponse {
  roles: RoleInfo[];
}

export interface RoleChoiceRequest {
  role_id: string;
}

export interface RoleChoiceResponse {
  role_id: string;
  match_pct: number;
  is_active: boolean;
}

export interface QuizQuestion {
  id: number;
  question: string;
  options: string[];
  correct: number;
  explanation?: string;
}

export interface QuizRequest {
  skill_ids: string[];
}

export interface QuizResponse {
  skill_id: string;
  questions: QuizQuestion[];
}

export interface QuizSubmitRequest {
  skill_id: string;
  answers: number[];
}

export interface QuizResult {
  skill_id: string;
  score_pct: number;
  old_confidence?: string;
  new_confidence?: string;
  new_level: number;
  confidence: string;
  explanations?: Array<{
    question_id?: number;
    selected?: number;
    correct?: number;
    is_correct?: boolean;
    explanation?: string;
  }>;
}

export interface GapItem {
  skill_id: string;
  name: string;
  weight: number;
  level_required: number;
  user_level: number;
  gap: number;
  est_hours: number;
}

export interface GapAnalysis {
  gaps: GapItem[];
  total_gap_hours: number;
  budget_hours: number;
  feasible: boolean;
  narrative: string;
}

export interface TrimRequest {
  skill_ids: string[];
}

export interface AddHoursRequest {
  hours_per_week: number;
}

export interface TaskInfo {
  id: string;
  title: string;
  minutes: number;
  acceptance: string[];
  resource_id: string | null;
  resource_title?: string | null;
  resource_url?: string | null;
  status: "todo" | "done" | string;
  done_at: string | null;
}

export interface ReplanWeekSummary {
  week_no: number;
  focus: string;
  task_count: number;
  hours_budget: number;
}

export interface ReplanPreview {
  before: ReplanWeekSummary[];
  after: ReplanWeekSummary[];
  replan_note: {
    summary: string;
    changes: string[];
  };
  carried_over_count: number;
  dropped_skills: string[];
}

export interface WeekInfo {
  id: string;
  week_no: number;
  focus: string;
  milestone: string;
  hours_budget: number;
  tasks: TaskInfo[];
}

export interface RoadmapResponse {
  id: string;
  role_id: string;
  version: number;
  status: string;
  created_at: string;
  weeks: WeekInfo[];
}

export interface TaskToggleRequest {
  task_id: string;
  status: "todo" | "done";
}

export interface TrendPoint {
  date: string;
  score: number;
}

export interface DashboardResponse {
  readiness: number;
  streak: number;
  week_completion: number;
  current_week: number;
  milestones: string[];
  trend: TrendPoint[];
}

export interface ProjectInfo {
  id: string;
  role_id: string;
  name: string;
  level: string;
  description: string;
  acceptance_checklist: string[];
  skills_used: string[];
  status: "not_started" | "in_progress" | "done" | string;
  repo_url: string | null;
}

export interface ProjectListResponse {
  projects: ProjectInfo[];
}

export interface ProjectUpdateRequest {
  status?: string | null;
  repo_url?: string | null;
}

export interface InterviewQuestion {
  skill_id: string;
  question: string;
}

export interface InterviewSet {
  questions: InterviewQuestion[];
}

export interface AnswerSubmit {
  question: string;
  answer: string;
  skill_id: string;
}

export interface AnswerFeedback {
  score: number;
  strengths: string;
  improve: string;
  model_outline: string;
}

export interface FunnelStep {
  step: string;
  count: number;
}

export interface InsightsResponse {
  d1_return_rate: number;
  d7_return_rate: number;
  weekly_task_completion: number;
  plan_adherence: number;
  replan_acceptance: number;
  funnel: FunnelStep[];
}

export interface EventCreate {
  name: string;
  props?: Record<string, unknown>;
}
