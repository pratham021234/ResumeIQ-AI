# ResumeIQ AI — Testing & Build Audit (`TEST_RESULTS.md`)

**Execution Policy:** All tests were executed read-only or against isolated databases (in-memory SQLite or a scratch copy of `resumeiq.db`) so existing databases and customer data were never modified.

---

## 1. Summary Matrix

| Suite / Check | Command Executed | Scope / Isolation | Result | Exit Code |
|---|---|---|---|---|
| **Backend Pytest Suite** | `..\.venv\Scripts\python.exe -m pytest tests/ -v --tb=short` | 37 tests (`test_api_endpoints.py`, `test_ats_scoring.py`, `test_auth_api.py`, `test_keyword_matcher.py`, `test_resume_parser.py`) using `:memory:` SQLite | **37 PASSED**, 0 FAILED, 16 warnings (Pydantic `class Config` deprecation) | `0` |
| **Environment Validation** | `..\.venv\Scripts\python.exe test_env_management.py` | 5 in-memory `Settings` validation tests | **5 PASSED**, 0 FAILED | `0` |
| **Comprehensive Backend Audit** | `audit_backend_comprehensive.py` against scratch copy `audit_copy.db` | 40 checks across models, bcrypt, JWT, parser, ATS determinism, synonyms, billing quotas, cascade delete, PDF gen, Copilot | **40 PASSED**, 0 FAILED, 0 WARNINGS | `0` |
| **Frontend TypeScript Check** | `cmd /c "npx tsc --noEmit"` | All `.ts`/`.tsx` files in `frontend/` | **PASSED** (0 type errors) | `0` |
| **Frontend ESLint** | `node ./node_modules/eslint/bin/eslint.js src` | All files in `frontend/src` | **FAILED** — **150 problems (49 errors, 101 warnings)** | `1` |
| **Frontend Production Build** | `cmd /c "npm run build"` | Next.js `16.4.0` Turbopack build | **FAILED** — `SecurityFatalError` (vulnerable Next.js `16.4.0`) | `1` |
| **Frontend Dependency Audit** | `cmd /c "npm audit --omit=dev"` | Production dependencies in `frontend/` | **FAILED** — **1 critical severity vulnerability** (`next 16.0.0 - 16.4.4`, fix `next@16.5.1`) | `1` |
| **Live Server Scripts** (`audit_api_live.py`, `test_billing_e2e.py`, `test_copilot_e2e.py`, `audit_frontend_pages.js`) | Not executed (require live running servers on `:8000`/`:3000` and mutate DB state) | Inspected statically | **Not Run** (billing E2E & copilot E2E mutate live DB rows) | N/A |

---

## 2. Detailed Backend Test Results

### A. Pytest Unit & API Suite (`backend/tests/`)
- **Environment:** Python `3.11.6`, `pytest 9.1.1`, SQLite `:memory:` via `StaticPool` (`backend/tests/conftest.py`).
- **Breakdown (37/37 passed in 16.37s):**
  - `tests/test_api_endpoints.py` (7 passed): root `/`, `/health`, unsupported `.exe` upload rejection, valid `.txt` upload, nonexistent resume/analysis 404, `/api/recruiter/status`.
  - `tests/test_ats_scoring.py` (6 passed): status mapping, formatting audit standard/penalties, full analysis bounds, **scoring determinism**, empty inputs.
  - `tests/test_auth_api.py` (9 passed): signup, duplicate signup 400, login valid/invalid/nonexistent, demo-login, `/api/auth/me` 401 without/with bad token & 200 with valid token, recruiter demo-login.
  - `tests/test_keyword_matcher.py` (8 passed): JD extraction, high/medium relevance, synonyms (`k8s`, `postgres`, `aws`), empty/punctuation JD, empty resume, negative match, special tokens (`C++`, `Node.js`, `CI/CD`).
  - `tests/test_resume_parser.py` (7 passed): `.txt`, synthetic `.pdf`, synthetic `.docx`, empty `.txt`, corrupt `.pdf`, binary `.exe`, missing contact info.
- **Coverage Gaps in `backend/tests/`:**
  - Zero tests for `billing.py` / `BillingService` (checkout, verify-payment, webhooks, cancel, downgrade).
  - Zero tests for `copilot.py` / `CopilotService`.
  - Zero tests for `ai.py` / `AIService` / `ResumeTailorService`.
  - Zero tests for `reports.py` / `PDFReportService`.
  - Zero tests for `recruiter.py` bulk screening, ranking, CSV/PDF export.
  - Zero tests for cross-user authorization / IDOR protection (which currently fails).

### B. Environment Management Suite (`backend/test_env_management.py`)
- **Result:** 5/5 passed.
- Verified `ConfigurationError` raised on empty `GEMINI_API_KEY`, empty `DATABASE_URL`, and 4 default `SECRET_KEY` strings in `production`, plus CORS origin merging.

### C. Comprehensive Backend Audit (`backend/audit_backend_comprehensive.py` via Scratch Copy)
- **Result:** 40/40 passed in safe scratch DB (`audit_copy.db` copied from `backend/resumeiq.db`).
- Confirmed 0.00 variance across 5 repeated ATS scoring runs `(80.9, 80.6, 93.9, 80.5)`, synonym matches, free plan 3-analysis limit enforcement, cascade delete of `Resume -> Analysis -> CandidateEvaluation`, `%PDF-` magic bytes from ReportLab, and `CopilotService` evaluation/analytics on 38 records.

---

## 3. Detailed Frontend Build, Lint & Security Audit Results

### A. TypeScript (`npx tsc --noEmit`)
- **Result:** Exit code `0` (no TypeScript compilation errors).
- **Important Caveat:** `tsc --noEmit` passes only because `CandidateDetail` (`frontend/src/types/index.ts:240-262`) declares `verified_skills: string[]` and `missing_skills: string[]`, masking the runtime mismatch with the backend (`List[Dict]`).

### B. ESLint (`node ./node_modules/eslint/bin/eslint.js src`)
- **Result:** Exit code `1` — **49 errors, 101 warnings (150 total problems)** across `frontend/src/`.
- **Error Categories:**
  - `@typescript-eslint/no-explicit-any` across `analysis/[id]/page.tsx`, `analyze/page.tsx`, `billing/page.tsx`, `editor/page.tsx`, `login/page.tsx`, `resumes/page.tsx`, `settings/page.tsx`, `signup/page.tsx`, `tailor/page.tsx`, `CandidateEvaluationModal.tsx`, `BulkScreeningView.tsx`, `CandidatesView.tsx`, `JobCreationModal.tsx`, `api.ts`, `types/index.ts`.
  - `react-hooks/immutability` (`billing/page.tsx:93, 101` — `loadBillingData` / `handleOpenCheckout` accessed before declaration).
  - `react-hooks/set-state-in-effect` (`copilot/page.tsx:94`, `resumes/page.tsx:66`, `CandidateEvaluationModal.tsx:55`).
  - `react-hooks/purity` (`CandidateEvaluationModal.tsx:626` — `Date.now()` called during render).
  - `react/no-unescaped-entities` (`copilot/page.tsx`, `editor/page.tsx`, `login/page.tsx`, `page.tsx`, `CandidateEvaluationModal.tsx`).
- **Execution Note:** Running `npm run lint` directly via PowerShell failed on `npm.ps1` due to Windows PowerShell ExecutionPolicy (`UnauthorizedAccess`); invoked via `cmd /c` / `node`.

### C. Next.js Production Build (`npm run build`)
- **Result:** Exit code `1` (`SecurityFatalError`).
- Compiled TypeScript and generated 20 static/partial-prerendered routes successfully, **then halted at the build security gate**:
  `Error [SecurityFatalError]: Your version of Next.js is affected by a known security vulnerability.`
  Next.js `16.4.0` is blocked by Next.js's built-in advisory check.

### D. `npm audit --omit=dev`
- **Result:** Exit code `1` — **1 critical severity vulnerability** in `next` (`16.0.0 - 16.4.4`), covering 10 advisories (including unauthenticated RCE in Image Optimization SVG and `use cache` typed arrays, Server Actions DoS, cache poisoning/disclosure, HttpOnly cookie exposure). Fix available: `next@16.5.1`.
- **Frontend Automated Tests:** None exist (`frontend/package.json` has no `test` script; `audit_frontend_pages.js` only checks HTTP 200 HTML response).
