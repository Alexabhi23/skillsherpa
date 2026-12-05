# SkillSherpa

AI career development platform for Indian engineering and BCA students. Maps claimed skills to real roles, verifies proficiency via diagnostic quizzes, calculates feasible study hours, streams weekly roadmaps, and adapts plans when life interrupts.

## Problem

Students waste months jumping between unstructured tutorials without knowing which skills actually matter for a target engineering role or whether their timeline is realistic. Typical online course completion sits at 5–15%.

## Solution

SkillSherpa pairs a deterministic planning engine with structured LLM generation:
- **Deterministic core:** computes role match percentages, gap hours, topological prerequisite ordering, weekly hour-budget packing, and weighted Readiness Scores.
- **Structured AI layer:** generates grounded explanations, diagnostic quizzes, weekly micro-tasks (20–45 min with acceptance criteria), neutral re-plan notes, and mock interview rubric feedback—strictly validated against `api/data/roles.json` and Pydantic v2 schemas.
- **Retention-first workflow:** "This Week" execution focus, Readiness Score trend, study streaks, guilt-free adaptive re-planning, and event-funnel analytics.

## Features

1. **Onboarding (Resumable 4-step):** Profile, claimed skills (L0–L3), interests, and weekly time budget (2–40 h/week, 4–24 weeks).
2. **Career Explorer & Compare:** 8 roles scored deterministically (`0.5*interest + 0.35*skill + 0.15*goal`) with side-by-side role comparison.
3. **Diagnostic Skill Quiz:** 5-question MCQs per skill (keyboard A–D navigation), upgrading confidence from `CLAIMED` to `QUIZZED`.
4. **Gap Analysis & Feasibility Check:** Flags over-budget plans with trim-scope and add-hours controls before roadmap generation.
5. **Streaming Weekly Roadmap (SSE):** Weeks stream live over `/api/roadmap/stream`, enforcing 20–45 min tasks, acceptance criteria, and curated official resources.
6. **Dashboard & Adaptive Re-plan:** Readiness Score (`0–100`), 7-day streak strip, trend chart, and BEFORE/AFTER diff modal when re-planning missed weeks.
7. **Portfolio Projects & Mock Interview:** Role-ranked project board (upgrades skills to `PROVEN`) and rubric-scored mock interviews for the 3 weakest skills.
8. **Product Insights:** D1/D7 return rates, weekly completion, plan adherence, re-plan acceptance, and user conversion funnel.

## Architecture

```mermaid
flowchart LR
  U[Student Browser] --> W[Next.js 15 App Router]
  W -->|/api/* rewrite| A[FastAPI Backend]
  A --> S[Deterministic Services: Matching, Scoring, Scheduler, Replan]
  A --> AI[LLMClient Adapter: Gemini / Anthropic / Groq / Mock]
  AI --> V[Pydantic + Grounding Validator + ai_cache]
  A --> DB[(SQLite / Postgres via SQLModel)]
  A --> D[(roles.json, resources.json, projects.json)]
```

## Tech Stack

- **Backend:** Python, FastAPI, Pydantic v2, SQLModel, SQLite (Postgres-ready via `DATABASE_URL`), argon2-cffi, PyJWT (httpOnly cookies)
- **Frontend:** Next.js (App Router), TypeScript (`strict: true`), Tailwind CSS (flat, 0-radius system), TanStack Query, `openapi-fetch`, `react-hook-form` + `zod`, Zustand, Recharts, lucide-react
- **Testing & Linting:** `pytest`, `ruff`, `vitest`, `@testing-library/react`, `playwright`, `eslint`, `scripts/check-flat.mjs`

## AI Tools, Models & APIs Used

- **Provider Adapter (`api/app/ai/`):** `LLMClient` protocol supporting `gemini` (Google Gemini `gemini-2.0-flash` JSON mode via `google-generativeai`), `anthropic`, `groq`, and deterministic `mock` (`LLM_PROVIDER=mock` default).
- **Guardrails:** SHA-256 `ai_cache`, PII stripping + 500-char prompt sanitization, per-user rate limiting, skill-ID grounding checks against `roles.json`, 2-attempt retry with error feedback, and deterministic fallbacks in `api/app/ai/fallback.py`.

## Setup & Run

```bash
# 1. Copy environment template
cp .env.example .env

# 2. Install backend & frontend dependencies
cd api && pip install -r requirements.txt
cd ../web && npm install

# 3. Seed demo user (Aarav)
cd ../api && python -m app.seed

# 4. Start backend and frontend (or run `make dev`)
# Terminal 1:
cd api && uvicorn app.main:app --reload --port 8000
# Terminal 2:
cd web && npm run dev
```

Open `http://localhost:3000`.

## Demo Credentials

- **Email:** `aarav@demo.com`
- **Password:** `demodemo123`
- Or click **"Try demo as Aarav"** on the landing or login page.

## Verification Commands

```bash
# Backend lint & tests
cd api && python -m ruff check . && python -m pytest -v

# Frontend lint (ESLint + flat-UI check), unit tests, and build
cd web && npm run lint && npm test && npm run build

# Regenerate OpenAPI TypeScript schema (with FastAPI running on :8000)
cd web && npm run gen:api

# End-to-end Playwright happy path (with both servers running)
cd web && npx playwright test
```

## Deployment

- **API (Render Native Python):** Deploy using [`render.yaml`](render.yaml) (`rootDir: api`, Python runtime pinned via [`api/.python-version`](api/.python-version) to `3.12`). Configure `DATABASE_URL` and `DATABASE_URL_UNPOOLED` (Neon PostgreSQL; auto-normalized to `postgresql+psycopg://`), `SECRET_KEY`, `CORS_ORIGINS`, `NEON_AUTH_BASE_URL`, `NEON_AUTH_JWKS_URL`, `LLM_PROVIDER=neon-gateway`, `NEON_AI_GATEWAY_BASE_URL`, `NEON_AI_GATEWAY_TOKEN`, `COOKIE_SECURE=true`, `COOKIE_SAMESITE=lax`, and `AUTO_SEED_DEMO=false`.
- **Web (Vercel):** Set root directory to `web` and set `API_URL` to your deployed Render FastAPI origin so `next.config.ts` rewrites `/api/*` seamlessly (preserving first-party `httpOnly` cookies). Also set `NEXT_PUBLIC_NEON_AUTH_URL` if using Neon Auth on the frontend.

## Hosted Link & Demo Video

- **Hosted App:** `<add Render/Vercel URL after deploy>`
- **Demo Video (Google Drive):** `<add 3-min demo video link>`

## 3-Minute Demo Script

1. **0:00–0:20 Landing & Auth:** Open `/`, show flat technical UI, click **Start free** (or **Try demo as Aarav**).
2. **0:20–0:45 Onboarding:** Complete 4-step stepper (`PROFILE` -> `SKILLS` -> `INTERESTS` -> `GOAL`), set 10 hrs/week for 12 weeks.
3. **0:45–1:10 Career Explorer & Compare:** Inspect ranked role matches, compare two roles side by side, choose **AI/ML Engineer**.
4. **1:10–1:35 Skill Quiz:** Answer 5 MCQ questions using keyboard A–D, show `CLAIMED -> QUIZZED` confidence upgrade.
5. **1:35–1:55 Gap & Feasibility:** Inspect gap hours vs budget, click **Build roadmap** to watch weeks stream live via SSE.
6. **1:55–2:25 Dashboard & Re-plan:** Complete a task checkbox (Readiness Score updates), click **Re-plan** to inspect the neutral BEFORE/AFTER diff modal and accept.
7. **2:25–3:00 Projects, Interview & Insights:** Move a portfolio project to `DONE`, submit a mock interview answer for rubric scoring (`n / 5`), and show funnel & retention metrics on `/insights`.

## Limitations & Next Steps

- Seeded single-persona demo analytics (`insights`) reflect local SQLite events until deployed to multi-user Postgres.
- Google Gemini live calls require setting `LLM_PROVIDER=gemini` and `GEMINI_API_KEY` in `.env`.
- Next: GitHub repository verification webhook for `PROVEN` projects and scheduled weekly email digests.
