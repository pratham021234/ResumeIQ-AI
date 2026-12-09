# ResumeIQ AI — Frontend Audit (`FRONTEND_AUDIT.md`)

**Framework:** Next.js `16.4.0` (App Router, Turbopack, `cacheComponents: true`, `partialPrefetching: true`), React `19.3.0`, TypeScript `^5`, Tailwind CSS `^4`, Recharts `^3.10.1`, Lucide Icons `^1.52.0`.

---

## 1. App Router Pages & Routes Audit (16 Routes)

| Route | File | Auth Guard? | Backend API Used | Status & Findings |
|---|---|---|---|---|
| `/` | `src/app/page.tsx` | Public | None | Static marketing page. **Issues**: Pricing preview (`$0`, `$19 Pro Pass`, `$39 Career Booster` at lines 402–463) contradicts `/pricing` and `/billing` (`₹0`, `₹299`, `₹1999`). Nav link `/#demo` (`Navbar.tsx:31`) has no matching `id="demo"` element on `page.tsx`. |
| `/login` | `src/app/login/page.tsx` | Public | `POST /auth/login`, `POST /auth/demo-login` | Functional email/password login + 1-click demo login. **Issues**: `api.demoLogin()` silently fakes success with `demo-token` if backend fails (`api.ts:122-134`); no "Forgot password" flow; stores JWT in `localStorage`. |
| `/signup` | `src/app/signup/page.tsx` | Public | `POST /auth/signup`, `POST /auth/demo-login` | Functional signup + 1-click demo login. No password strength rules, no email verification, no terms checkbox. |
| `/dashboard` | `src/app/dashboard/page.tsx` | **None** | `GET /dashboard/stats` | Renders stats, Recharts `AreaChart`, missing skills, recent analyses, suggestions. **Issues**: Initializes with `DEMO_STATS`; `api.getDashboardStats()` returns `DEMO_STATS` on error; line 121 hardcodes `Target Role: Stripe (Staff/Sr)`; unused `loading` state (never renders skeleton). |
| `/analyze` | `src/app/analyze/page.tsx` | **None** | `POST /resumes/upload`, `POST /analysis` | Complete upload/sample-resume + JD form + animated progress modal. **Issues**: Ignores `?resume_id=` passed by `/resumes` (`resumes/page.tsx:245`)! `api.runAnalysis()` catches errors (including 403 quota exceeded) and returns `DEMO_ANALYSIS`, navigating to `/analysis/demo-analysis-alex-stripe` instead of showing the paywall error! |
| `/analysis/[id]` | `src/app/analysis/[id]/page.tsx` | **None** | `GET /analysis/{id}`, `GET /analysis/demo/sample` | 5 tabs (`overview`, `keywords`, `skills`, `audit`, `sections`), radial `CircularScore`, PDF download. **Issues**: Silently falls back to `DEMO_ANALYSIS` on 404/network error; `KeywordChip` `onClickSection` routes to `/editor` without passing `resume_id` or section; PDF download opens unauthenticated URL in new tab. |
| `/resumes` | `src/app/resumes/page.tsx` | **None** | `GET /resumes`, `POST /resumes/upload`, `POST /resumes/{id}/duplicate`, `DELETE /resumes/{id}` | Upload modal, optimistic delete modal, duplicate button. **Issues**: Hardcodes `86% Avg ATS` (`line 208`), `3 Scans` (`line 229`), and `href="/analysis/demo-analysis-alex-stripe"` (`line 275`) on every resume card; `api.getResumes()` silently falls back to a fake demo resume on error; ESLint `react-hooks/set-state-in-effect` error on line 66. |
| `/tailor` | `src/app/tailor/page.tsx` | **None** | `GET /resumes`, `POST /ai/tailor` | Split-screen diff, change log filter tabs, ATS forecast card, TXT export. **Issues**: Pre-populates `tailorResult` with `DEMO_TAILOR_RESPONSE` on initial load (looks like user already ran tailoring); `api.tailorResume()` catches 403/500 and silently returns `DEMO_TAILOR_RESPONSE`; `savedSuccess` state unused; no PDF/DOCX export for tailored resume. |
| `/editor` | `src/app/editor/page.tsx` | **None** | `POST /ai/improve-bullet` | Split-screen text editor + Bullet Improver (4 styles). **Issues**: Ignores `?resume_id=` query param; hardcodes Alex Rivera's resume and 4 static weak bullets (`lines 155-160`); **"Save Version" button (`lines 118-127`) is fake**—never calls `api.updateResume()`; `handleImproveBullet` catches errors and returns hardcoded FastAPI text. |
| `/cover-letter` | `src/app/cover-letter/page.tsx` | **None** | `POST /ai/cover-letter` | Tone/length controls + live editor + TXT export. **Issues**: Never loads user's resumes or sends `resume_id`/`resume_text` to backend; silently falls back to `DEFAULT_COVER_LETTER` on 403/error (`lines 54-56`); never displays saved cover letter history (`GET /ai/cover-letters`). |
| `/reports` | `src/app/reports/page.tsx` | **None** | `GET /analysis`, `GET /reports/{id}/pdf` | Cards listing analyses with PDF download & interactive view links. **Issues**: Initializes with `[DEMO_ANALYSIS]`; `loading` state unused; no empty state. |
| `/billing` | `src/app/billing/page.tsx` | **None** | `GET /billing/overview`, `POST /billing/checkout`, `POST /billing/verify-payment`, `POST /billing/downgrade`, `POST /billing/cancel`, `POST /billing/simulate/*` | Comprehensive UI for plans, usage meters, mock Stripe/Razorpay modal, invoice table, receipt modal, and simulation toolbar. **Issues**: Exposes developer simulation toolbar (`lines 711-767`) in user UI; sends dummy `pi_mock_*`/`pay_mock_*` directly to `verify-payment`; `downgradeSubscription` sends `{plan_id}` which backend ignores; `checkoutSession` state unused; ESLint `react-hooks/immutability` errors (`lines 93, 101`). |
| `/pricing` | `src/app/pricing/page.tsx` | Public | None | Tier cards (`₹0`, `₹299`, `₹1999`) + comparison matrix + annual 20% toggle. **Issues**: Annual toggle changes displayed price (`₹239`, `₹1599`), but `/billing?plan=pro` has no annual billing support on backend! |
| `/settings` | `src/app/settings/page.tsx` | **None** | **None** | **100% UI-only**: Hardcoded `Alex Rivera` / `alex.rivera@example.com`, fake API key save ("Encrypted in your local profile session" — never saved anywhere), hardcoded `$19 / month` billing tab with non-functional buttons, ATS strictness radio buttons that aren't persisted or used. |
| `/recruiter` | `src/app/recruiter/page.tsx` | **Auto-demo** | `GET/POST/DELETE /recruiter/jobs`, `POST /recruiter/screen-batch`, `GET /recruiter/candidates`, `GET /recruiter/candidates/{id}`, `GET /recruiter/export/*` | 5-tab workspace. **Issues**: Auto-creates fake `recruiter-demo-elena` user in `localStorage` without a real JWT (`lines 83-95`); falls back to `DEMO_RECRUITER_JOBS` / `DEMO_RANKED_CANDIDATES` when backend returns empty array; `handleOpenCandidateDetail` crashes with `CandidateDetailModal` on live backend data (see §3). |
| `/copilot` | `src/app/copilot/page.tsx` | **None** | `GET /copilot/*`, `POST /copilot/*`, `PUT /copilot/candidate/{id}/stage` | Pipeline table, `CopilotAnalyticsView`, Architecture tab, `CandidateEvaluationModal`. **Issues**: `api.getCopilotJobs/Candidates` override empty live DB arrays with `DEMO_COPILOT_*`; `handleBatchEvaluate` fakes success message on error (`lines 159-162`); `selectedEvaluation` fallback ignores actual candidate strengths/concerns; ESLint `set-state-in-effect` error. |

---

## 2. Reusable Components Audit (`frontend/src/components/`)

| Component | Purpose | Issues Found |
|---|---|---|
| `layout/DashboardLayout.tsx` | App shell with sidebar & topbar | Topbar search input (`line 50`) and Notification bell (`line 69`) are non-functional; Plan badge (`Pro Plan`) and User avatar (`AR`, `Alex Rivera`, `alex.rivera@example.com`) are **100% hardcoded** (`lines 83, 91-101`). |
| `layout/Sidebar.tsx` | Primary left navigation | Hardcodes `Pro Plan` / `Active` card (`lines 147-152`) regardless of user subscription; `handleLogout` uses `window.location.href = '/login'` (ESLint warning). |
| `layout/Navbar.tsx` | Marketing header | Links `/#demo` which does not exist on landing page; no mobile hamburger menu (nav links hidden on `< md`). |
| `layout/Footer.tsx` | Marketing footer | Terms & Privacy links both point to `/pricing` (`lines 73-74`); claims `AES-256 Encryption` (`line 64`) which is not implemented. |
| `analysis/AuditFindingCard.tsx` | ATS formatting finding card | Clean; unused `isPassed` variable (`line 10`). |
| `ui/CircularScore.tsx` | SVG radial score gauge | Clean, reusable, dark-mode compatible. |
| `ui/KeywordChip.tsx` | Keyword match chip | Uses clickable `<span>` without `role="button"` or keyboard support (`lines 36-43`, accessibility issue). |
| `ui/ScoreBadge.tsx` | Status pill badge | Clean. |
| `ui/SkillBar.tsx` | Skill coverage progress bar | Clean; assumes `skill.priority` matches 3 exact strings. |
| `copilot/CandidateEvaluationModal.tsx` | 4-tab candidate deep-dive modal | ESLint errors (`set-state-in-effect`, `Date.now()` impure render, unescaped quotes). Rubric checklist state (`checkedRubricItems`) is local-only and lost on close. |
| `copilot/CopilotAnalyticsView.tsx` | Talent pool analytics & heatmap | **Bug (`lines 179-186`)**: Checks `dist.range === '90-100%'` etc. for bar colors, but backend emits `'90–100% (Tier 1 Elite)'`, so all bars render rose/red! Unused icon imports. |
| `recruiter/BulkScreeningView.tsx` | Drag/drop 1–100 resume uploader | `handleLoadDemoResumes` creates `File` objects with `.pdf`/`.docx` extensions containing plain ASCII text (`lines 113-144`) — PyMuPDF/python-docx fail on them on backend and hit silent text fallback! |
| `recruiter/CandidateDetailModal.tsx` | Candidate profile modal | **CRITICAL BUG**: Lines 282–319 render `verified_skills` and `missing_skills` as strings (`✓ {skill}`), while `GET /api/recruiter/candidates/{id}` returns objects `{skill_name, priority, match_percentage}` — crashes React on live data! |
| `recruiter/CandidatesView.tsx` | Ranked candidate table & filters | `experienceLevelFilter` state (`line 43`) is rendered nowhere and never applied (`eslint` unused warning). Clicking row opens detail modal. |
| `recruiter/JobsView.tsx` | Recruiter job cards & KPIs | **Bug (`line 38`)**: `... / jobs.filter(...).length || 80.5` — operator precedence / fallback yields `80.5%` when all jobs have 0 avg score, and `"Targeting Q4 hiring"` / `"< 2.1s"` (`lines 83, 114`) are hardcoded. |
| `recruiter/JobCreationModal.tsx` | Create job requisition modal | Clean form with quick templates; `any` type in catch. |
| `recruiter/RecruiterAuthModal.tsx` | Recruiter login/signup modal | **Broken Sign Up (`lines 38-65`)**: `isSignUp` toggle shows Full Name & Company fields, but `handleLogin` always calls `api.recruiterLogin` (never `/recruiter/auth/signup`), so recruiter signup in the modal fails! |
| `recruiter/RecruiterSidebar.tsx` | Recruiter workspace sidebar | Hardcodes `"Stripe Talent Team"` and `"Enterprise"` (`lines 172-173`). |
| `recruiter/ReportsView.tsx` | Recruiter export & score brackets | `jobs` prop unused; CSV/PDF export buttons open unauthenticated URLs via `window.open`. |
| `recruiter/SettingsView.tsx` | Recruiter settings form | **100% UI-only**: Local state only, no backend API persistence. |

---

## 3. Cross-Cutting Frontend Defects

1. **Silent Demo Fallbacks Mask Real Failures**: `frontend/src/lib/api.ts` catches errors in 15+ methods (`demoLogin`, `getResumes`, `runAnalysis`, `getAnalysis`, `getSampleAnalysis`, `getAllAnalyses`, `getDashboardStats`, `improveBullet`, `tailorResume`, `recruiterDemoLogin`, `getRecruiterJobs`, `getRankedCandidates`, `getBillingOverview`, `getCopilotJobs`, `getCopilotCandidates`, `getCopilotCandidateDetail`, `evaluateCopilotCandidate`, `getCopilotAnalytics`) and returns mock data instead of propagating auth/quota/network errors.
2. **Zero Route Protection**: No Next.js `middleware.ts` or client auth guard protects `/dashboard`, `/analyze`, `/resumes`, `/tailor`, `/editor`, `/cover-letter`, `/reports`, `/billing`, `/settings`, `/recruiter`, or `/copilot`.
3. **Broken TypeScript / API Contracts**:
   - `CandidateDetail` (`types/index.ts:240-262`) mismatches `CandidateDetailOut` (`schemas.py:311-332`) on `verified_skills`, `missing_skills`, and `scores`.
   - `api.downgradeSubscription` sends `{ plan_id }` to `POST /billing/downgrade`, which accepts no body.
   - `api.batchEvaluateCopilot` sends `min_score`, which `BatchEvaluateRequest` (`copilot.py:22-23`) ignores.
4. **Accessibility & Responsive Issues**:
   - Modals lack `role="dialog"`, `aria-modal="true"`, Escape-key close handlers, and focus trapping.
   - Multiple `<button>` elements with icon-only content lack `aria-label` (e.g., modal close `X` buttons, sidebar toggles).
   - Clickable `<span>` in `KeywordChip.tsx` and clickable `<tr>` in `CandidatesView.tsx` lack keyboard navigation (`tabIndex`, `onKeyDown`).
   - `Navbar.tsx` hides navigation links on mobile (`hidden md:flex`) with no mobile menu drawer.
5. **Lint Failures**: `eslint src` fails with **49 errors** (`@typescript-eslint/no-explicit-any`, `react/no-unescaped-entities`, `react-hooks/immutability`, `react-hooks/set-state-in-effect`, `react-hooks/purity`) and **101 warnings**.
