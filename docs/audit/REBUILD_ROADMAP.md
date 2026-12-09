# ResumeIQ AI — Rebuild & Productionization Roadmap (`REBUILD_ROADMAP.md`)

**Strategy:** Stabilize security and data integrity first, then wire real billing and grounded AI, then repair broken UX/contracts, and finally build missing SaaS modules in prioritized commercial phases.

---

## Milestone Sequence & Dependencies

### Milestone 1: Security Lockdown & Auth Foundation (Blocker — Week 1)
*Dependencies: None (First priority before any deployment).*
1. Upgrade `next` & `eslint-config-next` to patched `>=16.5.1` to resolve `SecurityFatalError` and critical advisories.
2. Remove `app.mount("/uploads", StaticFiles(...))` (`backend/main.py:57-58`).
3. Remove plaintext password fallback in `verify_password` (`backend/app/core/security.py:18-20`); fix `effective_jwt_secret` usage.
4. Eliminate `get_current_user_optional` demo fallback (`backend/app/api/deps.py:18-30`); require `get_current_user` on all user, AI, report, billing, recruiter, and copilot routes.
5. Enforce strict object ownership (`resource.user_id == current_user.id`) and remove `OR user_id IS NULL` leaks across `resumes.py`, `jobs.py`, `analysis.py`, `ai.py`, `reports.py`, `dashboard.py`.
6. Fix privilege escalations: default `/auth/signup` to `plan="free"`, remove auto-promotion in `/recruiter/auth/login`, gate `/recruiter/auth/signup` behind org/subscription checks, and gate `/demo-login` + `/billing/simulate/*` behind `ENVIRONMENT != "production"`.
7. Fix path traversal (`os.path.basename` + UUID filenames), CSV formula injection, and ReportLab XML escaping.
8. Add Redis/in-memory rate limiting (`RATE_LIMIT_PER_MINUTE`) and CORS hardening in production.

### Milestone 2: Database Migration to PostgreSQL + Alembic (Week 2)
*Dependencies: Milestone 1.*
1. Configure Alembic (`backend/alembic/`), remove `Base.metadata.create_all` and startup `seed_database` from `main.py` import path, and enable `PRAGMA foreign_keys=ON` for local SQLite tests.
2. Make `user_id` `nullable=False` on `resumes`, `job_descriptions`, `analyses`, `cover_letters`, `reports`; add `organization_id` and `organizations` / `organization_members` / `candidates` tables.
3. Add `refresh_tokens`, `password_reset_tokens`, `email_verification_tokens`, `ai_usage_logs`, `billing_webhook_events`, and `UNIQUE(user_id, month)` on `usage_trackers`.
4. Fix cascade & FK constraints (`CoverLetter.resume_id`/`job_id` `ON DELETE SET NULL`, `JobDescription -> CandidateEvaluation` cascade).
5. Clean up duplicate root/backend `resumeiq.db` and `uploads/` directories.

### Milestone 3: Frontend Contract Fixes, Auth Guards & Removal of Silent Mocks (Week 3)
*Dependencies: Milestones 1 & 2.*
1. Fix all 49 ESLint errors (and clean up 101 warnings) so `npm run lint` and `npm run build` pass cleanly.
2. Fix `CandidateDetailModal.tsx` crash by aligning `CandidateDetail` TS types with `CandidateDetailOut` (`{skill_name, priority, match_percentage}`).
3. Fix `CopilotAnalyticsView.tsx` score band color bug (`'90–100% (Tier 1 Elite)'`), `JobsView.tsx` average calculation bug, and `RecruiterAuthModal.tsx` signup bug.
4. Remove silent `DEMO_*` fallbacks from `frontend/src/lib/api.ts`; display real error/paywall/auth banners and Next.js `middleware.ts` route guards.
5. Wire real user profile/plan in `DashboardLayout.tsx` & `Sidebar.tsx`, connect `/editor` (`?resume_id=` + `Save Version` -> `PUT /resumes/{id}`), connect `/analyze` (`?resume_id=`), connect `/cover-letter` (`resume_id` + saved list), and unify pricing copy across `/`, `/pricing`, `/billing`, and `/settings`.
6. Replace unauthenticated `window.open` PDF/CSV links with authenticated blob downloads.

### Milestone 4: Grounded AI Pipeline & Truthfulness Enforcement (Week 4)
*Dependencies: Milestones 1–3.*
1. Use `settings.GEMINI_MODEL` consistently; implement structured JSON output schemas (`response_schema`).
2. Delete fabricating rules in `ResumeTailorService._tailor_rule_based` (no fake skills, no fake projects, no `"5+"` years default, no `+10` artificial forecast inflation).
3. Fix `analysis.py` re-analysis bug (persist and reuse real `contact_info` and `detected_headers` instead of hardcoded dummy data; generate real section analysis rather than static strings).
4. Add post-generation entity/metric diff guardrail (`ai_truth_validator.py`) + `ai_usage_logs` token/cost tracking.
5. Wire real LLM synthesis (with strict resume-evidence grounding) into `CopilotService` or clearly label deterministic vs LLM-generated insights.

### Milestone 5: Production Billing (Stripe & Razorpay) (Week 5)
*Dependencies: Milestones 1–3.*
1. Install official `stripe` and `razorpay` SDKs; wire real Checkout Session / Order creation.
2. Implement server-side payment verification + mandatory webhook signature validation (`Stripe-Signature`, `X-Razorpay-Signature`) with `billing_webhook_events` idempotency.
3. Implement real subscription cancellation, tier upgrades/downgrades, refund webhook handling, and Stripe Customer Portal / Razorpay subscriptions.
4. Enforce `BillingService.check_feature_access` on ALL gated routes (`/ai/improve-bullet`, `/ai/rewrite`, `/recruiter/*`, `/copilot/*`, `/resumes/upload` quotas) and remove `simulate/*` from production UI/API.

### Milestone 6: Async Workers, Private Storage & B2B Multi-Tenancy (Weeks 6–7)
*Dependencies: Milestones 1–5.*
1. Migrate local `./uploads` to private Supabase Storage / S3 with signed URLs.
2. Add Redis + ARQ/Celery worker for `/recruiter/screen-batch` (1–100 files asynchronously with progress polling) and batch Copilot evaluations.
3. Build Organization Management UI (`/org/settings`, team invites, RBAC) and Recruiter Settings backend persistence.
4. Expand automated test coverage (`pytest` for billing, copilot, IDOR/authz, AI guardrails + Playwright/Vitest for frontend).

### Milestone 7: Post-Launch Product Expansion (Weeks 8+)
*Dependencies: Milestones 1–6 verified in staging.*
- Job Seeker **Application Tracker** (`job_applications` CRUD + Kanban).
- Structured **Resume Builder** (section forms + ATS-safe PDF/DOCX export).
- **Email Notifications** (verification, password reset, billing receipts via Resend/SMTP) and **Customer Support** ticketing.

---

## Features That Should NOT Be Built Yet
Do **not** build these until Milestones 1–6 are complete and generating validated revenue/retention:
- **Campus Placement Portal** (high custom workflow overhead, separate institutional sales cycle).
- **Job Discovery / Job Board Aggregator** (scraping/API licensing complexity, low differentiation vs core ATS/Copilot).
- **Interactive Audio/Video Interview Studio** (high media infra cost; focus on text/rubric prep first).
- **Full Super Admin Backoffice Suite** (keep to simple CLI/minimal internal ops scripts until customer scale demands it).
- **Custom ATS Integrations (Greenhouse/Lever/Workday two-way sync)** (defer until enterprise B2B design partners commit).
