# ResumeIQ AI — Product Feature Inventory (`FEATURE_INVENTORY.md`)

**Classification Key:**
- **A**: Fully implemented and verified
- **B**: Implemented but needs improvement
- **C**: Partially implemented
- **D**: UI only
- **E**: Mock/demo implementation
- **F**: Not implemented
- **G**: Security-sensitive and blocked from launch

---

## 1. Module-Level Audit Matrix

| Product Module | Class | Evidence & Code Locations | Assessment & Gaps |
|---|---|---|---|
| **Resume Analyzer** | **B** / **G** | `backend/app/parsers/resume_parser.py`, `backend/app/scoring/ats_scoring.py`, `backend/app/api/analysis.py`, `frontend/src/app/analyze/page.tsx`, `frontend/src/app/analysis/[id]/page.tsx` | Deterministic scoring and PDF/DOCX parsing work and are verified by tests. **Gaps**: `analysis.py` uses `get_current_user_optional` (falls back to demo user), lacks ownership checks on `GET /api/analysis/{id}`, hardcodes dummy contact info when re-analyzing by `resume_id` (`analysis.py:123-128`), and `api.runAnalysis` silently returns `DEMO_ANALYSIS` on error (masking 403 quota errors). |
| **Resume Builder** | **F** | No builder routes or template/section-builder UI exist (`frontend/src/app/`). | Not implemented. Only raw-text editing (`/editor`) and file upload (`/resumes`) exist. |
| **Resume Editor / Bullet Improver** | **C** | `frontend/src/app/editor/page.tsx`, `backend/app/api/ai.py` (`/improve-bullet`, `/rewrite`), `backend/app/api/resumes.py` (`PUT /{id}`) | Backend `/improve-bullet` and `PUT /resumes/{id}` exist, **but**: `editor/page.tsx` ignores `?resume_id=`, hardcodes Alex Rivera's resume and 4 static weak bullets, its "Save Version" button (`editor/page.tsx:118-127`) only shows a toast and never calls `api.updateResume()`, and `/improve-bullet` has no auth or billing gate. |
| **Resume Tailoring** | **B** / **G** | `backend/app/ai/tailor_service.py`, `backend/app/api/ai.py:18-86`, `frontend/src/app/tailor/page.tsx` | End-to-end flow works and saves a tailored `Resume` + `ResumeVersion`. **Critical AI/Security Gaps**: Rule-based fallback (`_tailor_rule_based`) fabricates skills/projects; `expected_score` is artificially boosted (`max(current + 10, ...)` ); `tailor/page.tsx` swallows errors and displays `DEMO_TAILOR_RESPONSE`; `ai.py` lacks `resume_id` ownership verification. |
| **Cover Letter Generator** | **C** / **G** | `backend/app/ai/gemini_service.py:167-242`, `backend/app/api/ai.py:110-181`, `frontend/src/app/cover-letter/page.tsx` | Backend generates & persists `CoverLetter` rows. **Gaps**: Frontend `cover-letter/page.tsx` never sends `resume_id` or `resume_text`, silently falls back to `DEFAULT_COVER_LETTER` on error (hiding 403 paywall), and never renders saved cover letters from `GET /api/ai/cover-letters`. |
| **Career Copilot** (Job Seeker) | **F** | No job-seeker Career Copilot route/service exists (only B2B AI Hiring Copilot at `/copilot`). | Not implemented. |
| **Job Discovery** | **F** | No external job board / scraping / feed integration exists. | Not implemented. (`backend/app/api/jobs.py` only stores pasted target job descriptions.) |
| **Job Matching** | **B** | `ATSScoringEngine.calculate_full_analysis`, `keyword_extractor.py` | Deterministic keyword/skill/experience matching against a provided JD works cleanly. Not implemented as automated multi-job discovery matching. |
| **Application Tracker** | **F** | No application status/kanban/timeline model or UI for job seekers (`models.py`, `frontend/src/app/`). | Not implemented. (`CandidateEvaluation.stage` is only for recruiters.) |
| **Interview Studio** | **F** | No job-seeker mock interview, audio/video practice, or Q&A studio exists. | Not implemented. (Recruiter Copilot generates 4 static interview questions per candidate in `copilot_service.py`.) |
| **Recruiter Dashboard** | **G** / **C** | `frontend/src/app/recruiter/page.tsx`, `frontend/src/components/recruiter/*`, `backend/app/api/recruiter.py` | Multi-tab UI (`JobsView`, `CandidatesView`, `BulkScreeningView`, `ReportsView`, `SettingsView`) works against API. **Blocked from launch**: Auto-authenticates as `demo` recruiter in `recruiter/page.tsx:83-98`; backend `recruiter.py` has **zero auth/role checks** on jobs, candidates, and CSV/PDF exports; `CandidateDetailModal.tsx` crashes on live backend `verified_skills`/`missing_skills` objects; `SettingsView` save is local-only (no backend). |
| **Bulk Resume Screening** | **B** / **G** | `POST /api/recruiter/screen-batch` (`recruiter.py:325-484`), `BulkScreeningView.tsx` | Parses 1–100 PDF/DOCX/TXT files synchronously in request loop and scores deterministically. **Blocked**: No auth/recruiter/plan enforcement on endpoint; synchronous processing of 100 PDFs in one HTTP request will time out in production; demo button generates fake `.pdf` extension files containing plain text. |
| **AI Hiring Copilot** | **E** / **G** | `backend/app/services/copilot_service.py`, `backend/app/api/copilot.py`, `frontend/src/app/copilot/page.tsx`, `CandidateEvaluationModal.tsx`, `CopilotAnalyticsView.tsx` | **No AI/LLM integration**: 100% deterministic template strings masquerading as "AI Hiring Copilot". **Blocked**: Zero authentication or authorization on all `/api/copilot/*` endpoints; exposes all candidates' PII and notes publicly. |
| **Talent Intelligence** | **C** / **G** | `CopilotService.get_pipeline_analytics`, `CopilotAnalyticsView.tsx`, `ReportsView.tsx` | Computes real pool score distributions, stage funnel, and missing-skill frequencies from DB. **Gaps**: `hiring_velocity_days` is hardcoded (`1.4` / `1.5`, `copilot_service.py:402,498`); no auth or tenant scoping; `CopilotAnalyticsView.tsx:179-185` checks `'90-100%'` while backend returns `'90–100% (Tier 1 Elite)'` so bar colors always fall through to rose! |
| **Organization Management** | **F** | No `Organization`, `Workspace`, `TeamMember`, or `Invite` models or endpoints exist (`models.py`). | Not implemented. Multi-tenancy does not exist. |
| **Campus Placement** | **F** | No campus/cohort/university placement models or UI exist. | Not implemented. |
| **Billing** | **E** / **G** | `backend/app/api/billing.py`, `backend/app/services/billing_service.py`, `frontend/src/app/billing/page.tsx`, `frontend/src/app/pricing/page.tsx` | Database schema (`Plan`, `Subscription`, `Invoice`, `Payment`, `UsageTracker`) and UI exist. **Blocked**: Checkout and payment verification are 100% simulated; no Stripe/Razorpay SDK calls; webhooks are no-ops; `simulate/*` endpoints are exposed on production API without auth/admin guard; landing page & settings show USD `$19` while billing uses INR `₹299`. |
| **Super Admin** | **F** | No admin role, admin routes, user management, or system console exist. | Not implemented. |
| **Customer Support** | **F** | No support ticket, feedback, helpdesk, or contact form backend/UI exists. | Not implemented. |

---

## 2. Cross-Cutting Feature Classification Summary

| Feature / Capability | Class | Details |
|---|---|---|
| Deterministic ATS Scoring (`ATSScoringEngine`) | **A** | Verified 0.00 variance across 5 runs; 6 weighted dimensions. |
| Keyword & Synonym Matcher (`keyword_extractor.py`) | **A** | Verified catalog + alias matching (e.g., `k8s` ↔ `kubernetes`, `postgres` ↔ `postgresql`). |
| Resume File Parser (`ResumeParser`) | **B** | PDF/DOCX/TXT parsing works; DOCX `has_images`/`multi_column_detected` hardcoded `False`; `.doc` binary format unsupported despite extension whitelist. |
| Executive PDF Generation (`PDFReportService`) | **A** | Verified ReportLab PDF generation for analyses and recruiter leaderboards. |
| Signup / Login / JWT Auth (`/api/auth/*`) | **G** | Bcrypt + JWT exist, but `verify_password` has plaintext fallback (`security.py:18-20`), no email verification, no password reset, no refresh/revocation, signup grants free `pro` plan (`auth.py:22`), and `demo-login` is live in production. |
| Account Settings (`/settings`) | **D** | Purely client-side React state; "Save Changes", "Save API Key", "Manage Payment Method", and "Cancel Subscription" buttons do nothing on backend. |
| Topbar Search & Notifications (`DashboardLayout.tsx`) | **D** | Search input (`DashboardLayout.tsx:50`) and Bell button (`DashboardLayout.tsx:69`) have no handlers or state. |
| Landing Page Pricing & Hero Preview (`page.tsx`) | **D** | Hardcoded static preview and `$0/$19/$39` pricing cards unrelated to actual `₹0/₹299/₹1999` plans. |
| Dashboard Overview (`/dashboard`, `/api/dashboard/stats`) | **B** / **G** | Renders real DB aggregates, **but** leaks `user_id IS NULL` rows, counts all users' resumes (`db.query(Resume).count()`), and hardcodes `"Target Role: Stripe (Staff/Sr)"` (`dashboard/page.tsx:121`). |
| Audit Reports Library (`/reports`, `/api/reports/{id}/pdf`) | **G** | Works for PDF download, **but** `GET /api/reports/{id}/pdf` and `GET /api/reports/{id}` have zero authentication or ownership checks. |
| Environment Config & Validation (`config.py`) | **B** | Fails fast on missing `GEMINI_API_KEY`/`DATABASE_URL`/`SECRET_KEY`, **but** does not validate Stripe/Razorpay/Encryption secrets or disable demo auth in production. |
