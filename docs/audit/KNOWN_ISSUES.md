# ResumeIQ AI — Known Issues Register (`KNOWN_ISSUES.md`)

Consolidated register of all verified technical, security, AI-quality, billing, UX, and operational defects discovered during Phase 0 audit.

---

## 1. Critical Blockers (Must Fix Before Production)

1. **`get_current_user_optional` silent demo fallback (`backend/app/api/deps.py:18-30`)**: Anonymous or invalid-token requests silently authenticate as `demo@resumeiq.ai` (`pro` tier).
2. **Public `/uploads` static mount (`backend/main.py:57-58`)**: Exposes all uploaded resumes and reports publicly without authentication.
3. **Zero auth on Recruiter, Copilot, Reports, and single-resource GET/DELETE endpoints**: `copilot.py`, `reports.py`, `recruiter.py` (GET/DELETE/exports), `jobs.py` (GET/DELETE), `analysis.py` (`GET /{id}`) lack authentication and ownership checks.
4. **Object-level IDOR & `user_id IS NULL` leaks**: `resumes.py`, `jobs.py`, `analysis.py`, `ai.py`, `dashboard.py` never verify `resource.user_id == current_user.id` and leak `NULL`-owned rows.
5. **Global cross-tenant aggregation in `dashboard.py:36,66-97`**: `resumes_count`, `top_missing_skills`, `most_frequent_missing_keywords`, and `suggested_improvements` query all users' records.
6. **Simulated billing & payment bypass (`billing.py:201-306`, `billing_service.py`)**: `/verify-payment` activates paid plans for arbitrary `payment_id` without gateway API/HMAC verification; webhooks are stubs; `simulate/*` routes are live in production.
7. **Signup & login privilege escalations (`auth.py:22`, `recruiter.py:175-177, 200`)**: Standard signup grants `pro`; recruiter login auto-promotes any user to `is_recruiter=True`; recruiter signup grants `enterprise`.
8. **Path traversal in file uploads (`resumes.py:42-44`, `recruiter.py:351-353`)**: Unsanitized `file.filename` joined with `UPLOAD_DIR`.
9. **Plaintext password fallback (`security.py:18-20`)**: `verify_password` falls back to `plain_password == hashed_password` if bcrypt raises an exception.
10. **Next.js `16.4.0` Critical Security Vulnerability**: `npm run build` halts with `SecurityFatalError`; `npm audit` reports 1 critical vulnerability (10 advisories).

---

## 2. High-Priority Bugs & Functional Defects

11. **`CandidateDetailModal.tsx` runtime crash on live backend data**: `CandidateDetailModal.tsx:282-319` renders `verified_skills` and `missing_skills` as strings, whereas `GET /api/recruiter/candidates/{id}` (`recruiter.py:664-665`) returns `List[Dict]`.
12. **ESLint build gate failing**: 49 ESLint errors and 101 warnings across `frontend/src/`.
13. **`ResumeTailorService._tailor_rule_based` fabricates skills/projects (`tailor_service.py:175-311`)**: Overwrites user skills with hardcoded Python/FastAPI/AWS/K8s stack, invents a project if none exists, defaults to `5+` years, and pads `expected_score` by `+10` minimum.
14. **Silent `DEMO_*` fallbacks in `frontend/src/lib/api.ts`**: Masks 401/403/500 errors across 15+ API methods by returning Alex Rivera / Stripe demo payloads.
15. **Fake "Save Version" in `/editor` (`editor/page.tsx:118-127`)**: Only shows a local toast; never calls `api.updateResume()`. Ignores `?resume_id=`.
16. **`/analyze` ignores `?resume_id=` (`analyze/page.tsx`)**: Link from `/resumes` (`/analyze?resume_id=...`) does not pre-select the resume.
17. **`/resumes` card stats & links hardcoded (`resumes/page.tsx:208, 229, 275`)**: Every resume card displays `86% Avg ATS`, `3 Scans`, and links to `/analysis/demo-analysis-alex-stripe`.
18. **`/cover-letter` omits user resume & hides paywall (`cover-letter/page.tsx:43-60`)**: Never passes `resume_id`/`resume_text`; reverts to `DEFAULT_COVER_LETTER` on error.
19. **`CopilotAnalyticsView.tsx:179-186` score band color bug**: Exact string comparison `'90-100%'` fails against backend's `'90–100% (Tier 1 Elite)'`, turning all chart bars rose/red.
20. **`CopilotService.get_pipeline_analytics` ignores `job_id` for skill gaps (`copilot_service.py:474`)**: Pool skill gaps query all jobs even when `job_id` filter is active.
21. **`RecruiterAuthModal.tsx:38-65` broken signup**: Submitting the Sign Up view calls `api.recruiterLogin` instead of `/recruiter/auth/signup`.
22. **Re-analyzing stored `resume_id` corrupts formatting score (`analysis.py:123-128`)**: Passes dummy `candidate@example.com`, `(555) 000-0000`, and dummy `detected_headers` into `ATSScoringEngine`.
23. **`analysis.py:32-75` static `sections_analysis`**: Overwrites section strengths/issues/recommendations with hardcoded strings.
24. **CSV formula injection (`recruiter.py:689-706`) & ReportLab XML markup injection (`pdf_report_service.py`)**.
25. **Missing size/extension validation in `/recruiter/screen-batch` (`recruiter.py:344-366`)**: Synchronous processing of up to 100 unbounded files in a single request.

---

## 3. Architectural, Data & UX Debt

26. **No Alembic migrations**: Uses `Base.metadata.create_all` at import time (`main.py:23`) + SQLite-only `migrate_db.py`.
27. **SQLite `PRAGMA foreign_keys = 0`**: Foreign keys unenforced in local DBs; duplicate DBs exist at root `resumeiq.db` and `backend/resumeiq.db` (plus orphaned 31,027-row `analytics_events` table).
28. **UI-only dead features**: `/settings`, recruiter `SettingsView`, `DashboardLayout` search & bell icon, `CandidatesView` `experienceLevelFilter`, `/pricing` annual billing toggle.
29. **Inconsistent branding/pricing**: `$0/$19/$39` on `/` and `/settings` vs `₹0/₹299/₹1999` on `/pricing`, `/billing`, and backend.
30. **Hardcoded user identity in shell (`DashboardLayout.tsx:83,91-101`, `Sidebar.tsx:147`, `RecruiterSidebar.tsx:172`)**: Always renders `Alex Rivera` / `Pro Plan` / `Stripe Talent Team`.
31. **Unmetered & un-versioned AI calls**: `GEMINI_MODEL` config ignored (`gemini-2.5-flash` hardcoded); zero token/cost logging; no rate limiting (`RATE_LIMIT_PER_MINUTE` unused).
32. **Duplicate `lib/env.ts` files and dual `package-lock.json` files** in repo.
33. **Deprecated Pydantic v2 `class Config` in `schemas.py`** (16 pytest warnings).
34. **Zero automated tests** for billing, copilot, AI services, PDF generation endpoints, and frontend components.
