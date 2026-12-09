# ResumeIQ AI — Current State Audit (`CURRENT_STATE.md`)

**Audit Date:** 2026-12-09  
**Scope:** Complete inspection of `D:\ResumeIQ AI` (`backend/`, `frontend/`, root configuration, databases, and test suites).  
**Constraint:** Read-only verification against actual source code; no README claims accepted without code-level confirmation.

---

## 1. Executive Summary

ResumeIQ AI is a decoupled full-stack monorepo consisting of a **FastAPI** backend (`backend/`) and a **Next.js 16.4.0 (App Router, React 19.3, TypeScript, Tailwind CSS v4)** frontend (`frontend/`).

### What Actually Exists and Works Today
- **Deterministic ATS Scoring Engine (`backend/app/scoring/ats_scoring.py`, `keyword_extractor.py`)**: Pure Python weighted scoring formula (Formatting 20%, Keyword Match 25%, Skills Match 25%, Experience Relevance 15%, Resume Quality 10%, Education 5%) with synonym/alias normalization and 0.00 variance across repeated runs.
- **Document Parsing (`backend/app/parsers/resume_parser.py`)**: Real PDF parsing via PyMuPDF (`pymupdf`) and DOCX parsing via `python-docx`, extracting text, contact info (email, phone, LinkedIn, GitHub), layout flags (multi-column heuristic, images, tables/drawings), and section segmentation.
- **Executive PDF Reports (`backend/app/services/pdf_report_service.py`)**: Generates valid ReportLab PDF files for individual ATS audits and recruiter candidate leaderboards.
- **Core Persistence & CRUD**: 18 SQLAlchemy ORM models in `backend/app/models/models.py` backed by SQLite locally (`backend/resumeiq.db`, 13.27 MB, plus a separate stale `resumeiq.db` at repo root, 290 KB).
- **Frontend UI & Navigation**: 16 App Router pages and 20 components under `frontend/src/` implementing job-seeker workflows, recruiter portal views, AI Hiring Copilot views, and billing screens.

### Why It Is NOT Production-Ready Today
1. **Severe Authentication & Authorization Failures**: `get_current_user_optional` (`backend/app/api/deps.py:18-30`) silently logs unauthenticated or invalid-token callers in as `demo@resumeiq.ai`. Almost every endpoint either uses `get_current_user_optional` or has **no auth dependency at all** (`reports.py`, `copilot.py`, `recruiter.py` GET/DELETE routes, `jobs.py` GET/DELETE routes, `analysis.py` GET by ID).
2. **Public Exposure of Candidate Resumes & Reports**: `backend/main.py:57-58` mounts `./uploads` publicly via `StaticFiles` at `/uploads` with no auth, exposing 39+ uploaded resumes (including real candidate PDF/DOCX files in `backend/uploads/`) and generated reports.
3. **Zero Object-Level Ownership / Multi-Tenant Isolation**: Endpoints fetching or deleting by `resume_id`, `job_id`, `analysis_id`, or `cover_letter` never check `resource.user_id == current_user.id`. Any user can read/modify/delete any other user's resources, and list queries intentionally leak rows where `user_id IS NULL`.
4. **Simulated Billing Accepted as Real Payment**: `POST /api/billing/verify-payment` (`backend/app/api/billing.py:201-224`) activates paid subscriptions (`pro`, `recruiter`) with **zero Stripe/Razorpay API or signature verification**—any client can pass an arbitrary `payment_id`. Webhook endpoints (`/webhook/stripe`, `/webhook/razorpay`) are stubs that ignore signatures and payloads.
5. **AI Fabrication in Fallbacks & Silent Mock Degradations**: When Gemini fails or is unavailable, `ResumeTailorService._tailor_rule_based` (`backend/app/ai/tailor_service.py:175-311`) overwrites the candidate's Skills section with hardcoded Python/FastAPI/AWS/K8s technologies and fabricates a fake project if none exists. On the frontend, `frontend/src/lib/api.ts` catches API errors across 15+ methods and silently returns hardcoded `DEMO_*` objects (Alex Rivera / Stripe).
6. **Frontend Quality & Contract Drift**: ESLint fails with **49 errors and 101 warnings** (`ESLINT_EXIT=1`), and `CandidateDetailModal.tsx` expects `string[]` for `verified_skills`/`missing_skills` while `GET /api/recruiter/candidates/{analysis_id}` returns `List[Dict]` objects—causing a React runtime crash on live data.

---

## 2. Repository & Runtime Topology

| Layer | Technology / Version (Observed) | Entrypoint | Status |
|---|---|---|---|
| Backend API | FastAPI `0.141.1`, Uvicorn `0.52.4`, Python `3.11.6` | `backend/main.py` | Runs locally; `requirements.txt` pins lower bounds (`>=0.110.0`) |
| ORM / Database | SQLAlchemy `2.1.3`, SQLite (`resumeiq.db`) | `backend/app/core/database.py` | Uses `Base.metadata.create_all`; `PRAGMA foreign_keys = 0` |
| Parsing / PDF | PyMuPDF `1.28.2`, `python-docx 1.2.0`, ReportLab `5.0.1` | `backend/app/parsers/`, `backend/app/services/pdf_report_service.py` | Functional |
| AI Client | `google-genai 2.28.0` | `backend/app/ai/gemini_service.py` | Hardcodes `gemini-2.5-flash` (ignores `GEMINI_MODEL`) |
| Frontend | Next.js `16.4.0` (Turbopack), React `19.3.0`, TypeScript `^5` | `frontend/src/app/layout.tsx` | `tsc --noEmit` passes; `eslint` fails (49 errors) |
| Deployment Config | `backend/Procfile`, `backend/railway.json` | `uvicorn main:app` | Single-process assumptions; local disk `./uploads` |

---

## 3. Environment & Workspace Anomalies Observed

1. **Duplicate Databases & Upload Directories**:
   - `backend/resumeiq.db` (13.27 MB) contains 4 users, 43 resumes, 38 analyses, 38 `candidate_evaluations`, and 31,027 rows in an orphaned `analytics_events` table (no SQLAlchemy model exists for `analytics_events` in `models.py`).
   - Root `resumeiq.db` (290 KB) contains 8 users, 5 resumes, 4 analyses.
   - Both `uploads/` (repo root) and `backend/uploads/` exist; `backend/uploads/` holds 39 uploaded PDF/DOCX/TXT resume files (many containing real PII in filenames) and 3 report PDFs.
2. **Duplicate `env.ts` in Frontend**: Both `frontend/src/lib/env.ts` (actual implementation) and `frontend/lib/env.ts` (re-export shim) exist.
3. **Dual Lockfiles Warning**: Both root `package-lock.json` and `frontend/package-lock.json` exist, triggering a Next.js Turbopack workspace root warning.
4. **Inconsistent Pricing Copy**:
   - Landing page (`frontend/src/app/page.tsx:402-463`) and Settings Billing tab (`frontend/src/app/settings/page.tsx:185`) advertise **$0 / $19 / $39 USD** ("Pro Pass", "Career Booster").
   - Pricing page (`frontend/src/app/pricing/page.tsx`), Billing page (`frontend/src/app/billing/page.tsx`), and Backend `BillingService.seed_plans` (`backend/app/services/billing_service.py:25-78`) implement **₹0 / ₹299 / ₹1999 INR** ("Free", "Pro", "Recruiter").
5. **Unimplemented Env Variables**: `.env.example` and `config.py` declare `STRIPE_SECRET_KEY`, `RAZORPAY_KEY_SECRET`, `SUPABASE_*`, `GOOGLE_CLIENT_ID/SECRET`, `NEXTAUTH_*`, `ENCRYPTION_KEY`, `POSTHOG_API_KEY`, `SENTRY_DSN`, `SMTP_*`, `RESEND_API_KEY`, `RATE_LIMIT_PER_MINUTE` — **none of these integrations are wired in application code**.

---

## 4. Verification Summary (README Claims vs Code Reality)

| README Claim | Code Reality |
|---|---|
| "Strict Zero-Hallucination Policy: never fabricates numbers, percentages, or credentials" | **False in fallback path**: `tailor_service.py` fabricates hardcoded skills (`Python, Go, FastAPI, Kubernetes...`), defaults years to `5+`, fabricates a project section, and adds `+10` minimum to `expected_score`. |
| "Integrated Stripe and Razorpay checkout flows" | **Simulated only**: `billing_service.py` generates fake `stripe_sess_*` / `order_razorpay_*` IDs with no SDK/API calls; `verify-payment` trusts client input unconditionally. |
| "Usage Enforcement: Server-side monthly usage metering and feature gating" | **Bypassable**: `ai/improve-bullet` and `ai/rewrite` have zero auth/gating; `resumes/upload` has no quota cap; unauthenticated requests auto-map to `demo@resumeiq.ai` (which has `pro` plan). |
| "Fail-Fast Startup Validation... Zero Hardcoded Secrets" | **Partial**: `SECRET_KEY` defaults to `"super-secret-development-key-resumeiq-ai-2026"` in dev; `STRIPE_*` and `RAZORPAY_*` default to mock strings even in production (`validate_settings` does not check them). |
| "AI Hiring Copilot... LLM contextual synthesis" | **Purely rule-based**: `CopilotService` (`backend/app/services/copilot_service.py`) makes **zero LLM calls**; all summaries, verdicts, strengths, concerns, and 4 interview questions are static string templates. |
