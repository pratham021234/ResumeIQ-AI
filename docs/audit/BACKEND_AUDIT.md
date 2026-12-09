# ResumeIQ AI — Backend Audit (`BACKEND_AUDIT.md`)

**Stack:** FastAPI `0.141.1`, SQLAlchemy `2.1.3`, Pydantic `2.13.4`, Uvicorn `0.52.4`, Python `3.11.6`.  
**Entrypoint:** `backend/main.py`

---

## 1. Application Initialization & Middleware (`backend/main.py`, `backend/app/core/`)

- **Database Init on Import**: `Base.metadata.create_all(bind=engine)` and `seed_database(db)` execute at module import time in `backend/main.py:23-30` (before FastAPI lifespan), which can cause race conditions under multi-worker Uvicorn (`--workers 4`) and silently catches seeding exceptions (`print(...)`).
- **CORS (`main.py:39-54`)**: Merges hardcoded localhost origins with `settings.parsed_cors_origins`, and enables `allow_credentials=True`, `allow_methods=["*"]`, `allow_headers=["*"]`.
- **Static Files Exposure (`main.py:57-58`)**: `app.mount("/uploads", StaticFiles(directory=settings.UPLOAD_DIR), name="uploads")` publicly exposes every uploaded resume and generated PDF report without authentication.
- **Configuration (`app/core/config.py`)**:
  - Loads `.env` / `.env.local` from CWD, `backend/`, and repo root.
  - `validate_settings` halts if `GEMINI_API_KEY`, `DATABASE_URL`, or `SECRET_KEY` is blank, and rejects 4 specific default `SECRET_KEY` strings when `ENVIRONMENT == "production"`.
  - **Bugs/Gaps**: `security.py` uses `settings.SECRET_KEY` instead of `settings.effective_jwt_secret`; Stripe/Razorpay secrets default to `*_mock_*` strings even in production; `GEMINI_API_KEY` is required at startup even though fallback services exist.
- **Database Session (`app/core/database.py`)**: Does not enable `PRAGMA foreign_keys=ON` for SQLite; `deps.py` duplicates `get_db()` instead of importing `app.core.database.get_db`.
- **Security Helpers (`app/core/security.py`)**:
  - Truncates passwords to 72 bytes for bcrypt.
  - **Critical flaw (`lines 18-20`)**: `verify_password` catches any exception from `bcrypt.checkpw` and falls back to `return plain_password == hashed_password`.
  - JWTs contain only `{"exp", "sub"}` (no `iat`, `jti`, `iss`, `aud`, or token type/revocation).

---

## 2. Complete Endpoint-by-Endpoint Audit

### A. System & Root (`backend/main.py`)
| Method | Route | Purpose | Auth | Authz | DB Ops | External | Status | Vulnerabilities & Required Improvements |
|---|---|---|---|---|---|---|---|---|
| `GET` | `/` | Service banner | None | None | None | None | Working | Acceptable public health/info endpoint; remove version/internal details in prod if desired. |
| `GET` | `/health` | Health check | None | None | None | None | Working | Should verify DB connectivity (`SELECT 1`) for readiness probes. |

### B. Authentication (`backend/app/api/auth.py`)
| Method | Route | Purpose | Auth | Authz | DB Ops | External | Status | Vulnerabilities & Required Improvements |
|---|---|---|---|---|---|---|---|---|
| `POST` | `/api/auth/signup` | Register user | None | None | Insert `User` | None | Working | **Issues**: Hardcodes `plan="pro"` (`line 22`) giving every new user free Pro tier; no password complexity check; no email verification; no rate limit. |
| `POST` | `/api/auth/login` | Email/password login | None | None | Query `User` | None | Working | **Issues**: `verify_password` plaintext fallback; no brute-force rate limit or account lockout; no refresh token. |
| `POST` | `/api/auth/demo-login` | 1-click demo login | None | None | Query/Seed `demo@resumeiq.ai` | None | Working | **Critical**: Enabled unconditionally in production (`ENVIRONMENT=production`), allowing anyone to mint a `pro` JWT. Must be gated to development/demo mode only. |
| `GET` | `/api/auth/me` | Current user profile | `get_current_user` (JWT required) | Self | Query `User` | None | Working | Returns `UserOut` safely (no `hashed_password`). |

### C. Resumes (`backend/app/api/resumes.py`)
| Method | Route | Purpose | Auth | Authz | DB Ops | External | Status | Vulnerabilities & Required Improvements |
|---|---|---|---|---|---|---|---|---|
| `POST` | `/api/resumes/upload` | Upload & parse PDF/DOCX/TXT | `get_current_user_optional` | **Broken** | Insert `Resume`, `ResumeVersion`, update `UsageTracker` | Local disk + PyMuPDF/docx | Working | **Critical**: Unauthenticated callers become `demo@resumeiq.ai`; **Path Traversal** (`safe_filename = f"{uuid}_{file.filename}"` uses unsanitized `file.filename`!); **Public exposure** under `/uploads`; magic-byte/MIME validation missing (`.doc` fails); no upload quota check. |
| `GET` | `/api/resumes` | List user resumes | `get_current_user_optional` | **Broken** | Query `Resume` | None | Working | **Critical**: Unauthenticated callers get `demo@resumeiq.ai`'s resumes; query includes `Resume.user_id.is_(None)` leaking orphaned uploads to every user! |
| `GET` | `/api/resumes/{resume_id}` | Get single resume | `get_current_user_optional` | **IDOR** | Query `Resume` | None | Working | **Critical IDOR**: `current_user` is never checked against `resume.user_id`! Any user or anonymous caller can read any resume (`raw_text` PII). |
| `PUT` | `/api/resumes/{resume_id}` | Update resume & add version | `get_current_user_optional` | **IDOR** | Update `Resume`, Insert `ResumeVersion` | None | Working | **Critical IDOR**: Never checks `resume.user_id == current_user.id`. Unauthenticated users can overwrite any resume. |
| `POST` | `/api/resumes/{resume_id}/duplicate` | Clone resume | `get_current_user_optional` | **IDOR** | Query `Resume`, Insert `Resume` + `ResumeVersion` | None | Working | **Critical IDOR**: Any caller can clone any user's resume into their own account! |
| `DELETE` | `/api/resumes/{resume_id}` | Delete resume & cascade | `get_current_user_optional` | **IDOR** | Update `CoverLetter`, Delete `CandidateEvaluation`, Delete `Resume` | `os.remove` | Working | **Critical IDOR**: Any caller can delete any resume by ID. Also `os.remove` may delete a shared `file_path` if duplicated! |

### D. Job Descriptions (`backend/app/api/jobs.py`)
| Method | Route | Purpose | Auth | Authz | DB Ops | External | Status | Vulnerabilities & Required Improvements |
|---|---|---|---|---|---|---|---|---|
| `POST` | `/api/jobs` | Create JD & extract keywords | `get_current_user_optional` | **Broken** | Insert `JobDescription` | None | Working | Maps unauthenticated callers to demo user; lacks `get_current_user`. |
| `GET` | `/api/jobs` | List JDs | `get_current_user_optional` | **Broken** | Query `JobDescription` | None | Working | Leaks `user_id IS NULL` rows; unauthenticated callers see demo jobs. |
| `GET` | `/api/jobs/{job_id}` | Get single JD | **None** | **IDOR** | Query `JobDescription` | None | Working | Zero auth; any caller can fetch any JD by ID. |
| `DELETE` | `/api/jobs/{job_id}` | Delete JD | **None** | **IDOR** | Delete `JobDescription` | None | Working | **Critical**: Unauthenticated anyone can delete any job description (and cascade-delete all linked `Analysis` rows!). |

### E. Analysis (`backend/app/api/analysis.py`)
| Method | Route | Purpose | Auth | Authz | DB Ops | External | Status | Vulnerabilities & Required Improvements |
|---|---|---|---|---|---|---|---|---|
| `POST` | `/api/analysis` | Run deterministic ATS scan + PDF | `get_current_user_optional` | **IDOR / Broken** | Insert `Resume`/`JobDescription`/`Analysis`/children/`Report`, update `UsageTracker` | ReportLab PDF | Working | **Issues**: Unauthenticated callers become `demo@resumeiq.ai` (`pro` plan -> bypasses free tier limit!); when `req.resume_id` is passed, never checks ownership AND **hardcodes fake contact info** (`candidate@example.com`, `(555) 000-0000`) & `detected_headers` (`lines 123-128`) skewing formatting score!; `req.job_id` has no ownership check. |
| `GET` | `/api/analysis` | List analyses | `get_current_user_optional` | **Broken** | Query `Analysis` + N+1 child queries | None | Working | Leaks `user_id IS NULL`; unauthenticated gets demo user's analyses; N+1 queries inside `build_analysis_response`. |
| `GET` | `/api/analysis/demo/sample` | Get demo analysis | **None** | Public | Query/Seed `Analysis` | None | Working | Acceptable if strictly scoped to public demo fixture; returns `sections_analysis` with hardcoded static strings (`lines 32-75`). |
| `GET` | `/api/analysis/{analysis_id}` | Get analysis details | **None** | **IDOR** | Query `Analysis` + children | None | Working | **Critical IDOR**: Zero auth; any user/anonymous caller can read any candidate's analysis by UUID. |

### F. AI Engine (`backend/app/api/ai.py`)
| Method | Route | Purpose | Auth | Authz | DB Ops | External | Status | Vulnerabilities & Required Improvements |
|---|---|---|---|---|---|---|---|---|
| `POST` | `/api/ai/tailor` | Tailor resume to JD & save | `get_current_user_optional` | **IDOR / Bypass** | Query `Resume`, Insert tailored `Resume` + `ResumeVersion`, update `UsageTracker` | Gemini (`gemini-2.5-flash`) or rule-based fallback | Working (with defects) | **Issues**: No ownership check on `data.resume_id`; unauthenticated callers map to `demo@resumeiq.ai` (`pro` plan) bypassing paywall; fallback fabricates skills/projects; `ats_forecast` artificially boosts score. |
| `POST` | `/api/ai/improve-bullet` | Rewrite single bullet | **None** | **None** | None | Gemini or rule-based fallback | Working | **Issues**: Completely unauthenticated & unmetered (anyone can exhaust Gemini quota/cost); no rate limiting; silent fallback on Gemini error. |
| `POST` | `/api/ai/rewrite` | Rewrite text section | **None** | **None** | None | Gemini or rule-based fallback | Working | **Issues**: Completely unauthenticated & unmetered; silent fallback returns `text + " (Optimized...)"`. |
| `POST` | `/api/ai/cover-letter` | Generate & save cover letter | `get_current_user_optional` | **IDOR / Bypass** | Query `Resume`, Insert `CoverLetter`, update `UsageTracker` | Gemini or static template | Working | **Issues**: No ownership check on `data.resume_id`; unauthenticated falls back to `demo` (`pro`); silent static template fallback omits user's resume entirely. |
| `GET` | `/api/ai/cover-letters` | List cover letters | `get_current_user_optional` | **Broken** | Query `CoverLetter` | None | Working | Unauthenticated falls back to demo user; leaks `user_id IS NULL` rows. |

### G. Reports (`backend/app/api/reports.py`)
| Method | Route | Purpose | Auth | Authz | DB Ops | External | Status | Vulnerabilities & Required Improvements |
|---|---|---|---|---|---|---|---|---|
| `GET` | `/api/reports/{analysis_id}/pdf` | Download/generate PDF report | **None** | **IDOR** | Query `Report`/`Analysis`/`Resume`/`JobDescription` | ReportLab PDF | Working | **Critical IDOR**: Zero auth; anyone with `analysis_id` can download candidate's PDF audit report; also does not save a `Report` row when generated on-the-fly (`lines 41-46`). |
| `GET` | `/api/reports/{analysis_id}` | Get report metadata | **None** | **IDOR** | Query `Report` | None | Working | Zero auth; exposes internal filesystem `file_path` in `ReportOut`. |

### H. Dashboard (`backend/app/api/dashboard.py`)
| Method | Route | Purpose | Auth | Authz | DB Ops | External | Status | Vulnerabilities & Required Improvements |
|---|---|---|---|---|---|---|---|---|
| `GET` | `/api/dashboard/stats` | Aggregated candidate stats | `get_current_user_optional` | **Broken** | Query `Analysis`, `Resume`, `SkillGap`, `KeywordMatch`, `Recommendation` | None | Working | **Critical Data Leak**: `resumes_count` (`line 36`), `missing_skills` (`lines 66-73`), `missing_kw` (`lines 82-89`), and `recs` (`line 97`) query **ALL users' rows globally** without filtering by `user_id`! Also falls back to hardcoded `Docker`/`FastAPI` strings if empty. |

### I. Recruiter Portal (`backend/app/api/recruiter.py`)
| Method | Route | Purpose | Auth | Authz | DB Ops | External | Status | Vulnerabilities & Required Improvements |
|---|---|---|---|---|---|---|---|---|
| `POST` | `/api/recruiter/auth/demo-login` | Demo recruiter JWT | None | None | Query/Seed/Create `recruiter@resumeiq.ai` | None | Working | **Critical**: Always active in production; creates `enterprise` recruiter user. |
| `POST` | `/api/recruiter/auth/login` | Recruiter login | None | **Privilege Escalation** | Query/Create/Update `User` | None | Working | **Critical Privilege Escalation (`lines 175-177`)**: Any regular job seeker logging in here gets `user.is_recruiter = True` automatically! Also auto-creates `recruiter@resumeiq.ai` on the fly (`line 156`). |
| `POST` | `/api/recruiter/auth/signup` | Recruiter signup | None | **Privilege Escalation** | Insert `User` | None | Working | Grants free `plan="enterprise"` and `is_recruiter=True` to anyone with zero payment/verification! |
| `GET` | `/api/recruiter/status` | Feature flag check | None | None | None | None | Working | Returns `ENABLE_RECRUITER_DASHBOARD`. |
| `GET` | `/api/recruiter/jobs` | List all jobs | **None** | **No Tenant Isolation** | Query `JobDescription`, `Analysis` | None | Working | Zero auth; returns ALL users' job descriptions globally; N+1 queries. |
| `POST` | `/api/recruiter/jobs` | Create job requisition | `get_current_user_optional` | **No Role Check** | Insert `JobDescription` | None | Working | No `is_recruiter` or plan check; falls back to demo user. |
| `GET` | `/api/recruiter/jobs/{job_id}` | Get job requisition | **None** | **IDOR** | Query `JobDescription`, `Analysis` | None | Working | Zero auth or ownership check. |
| `DELETE` | `/api/recruiter/jobs/{job_id}` | Delete job requisition | **None** | **IDOR** | Delete `JobDescription` | None | Working | **Critical**: Unauthenticated anyone can delete any job and cascade-delete analyses/evaluations. |
| `POST` | `/api/recruiter/screen-batch` | Upload & screen 1–100 resumes | `get_current_user_optional` | **No Role/Plan Check** | Insert `Resume`, `Analysis`, `AnalysisScore`, `SkillGap` | Disk + PyMuPDF/docx | Working | **Critical**: No auth, no `is_recruiter`/plan check, **path traversal** via `file.filename` (`line 351`), no per-file size limit (DoS), synchronous loop blocks worker, stores candidate PII without consent/retention. |
| `GET` | `/api/recruiter/candidates` | Ranked candidate list | **None** | **PII Leak** | Query `Analysis`, `Resume`, `JobDescription`, `AnalysisScore`, `SkillGap` | None | Working | **Critical PII Leak**: Zero auth; leaks all candidates' names, emails, phones, scores globally across all tenants; `experience_level` query param accepted (`line 592`) but ignored! |
| `GET` | `/api/recruiter/candidates/{analysis_id}` | Candidate full detail + raw text | **None** | **PII Leak / Contract Bug** | Query `Analysis`, `Resume`, `JobDescription`, `AnalysisScore`, `SkillGap` | None | Broken w/ UI | **Critical PII Leak**: Zero auth; returns full `raw_resume` of any candidate. **Bug**: Returns `missing_skills`/`verified_skills` as `List[Dict]` and `scores` as `List[Dict]`, crashing `CandidateDetailModal.tsx`. |
| `GET` | `/api/recruiter/export/csv` | Export candidate leaderboard CSV | **None** | **PII Leak / CSV Injection** | Query all `Analysis` | None | Working | **Critical**: Zero auth; leaks all candidates' PII; vulnerable to CSV formula injection (`=`, `+`, `-`, `@`). |
| `GET` | `/api/recruiter/export/pdf` | Export leaderboard PDF | **None** | **PII Leak** | Query all `Analysis` | ReportLab PDF | Working | **Critical**: Zero auth; writes PDFs into public `./uploads` (`line 732`) without cleanup. |

### J. Billing (`backend/app/api/billing.py`)
| Method | Route | Purpose | Auth | Authz | DB Ops | External | Status | Vulnerabilities & Required Improvements |
|---|---|---|---|---|---|---|---|---|
| `GET` | `/api/billing/overview` | Plan, sub, usage, invoices, payments | `get_current_user_optional` | **Broken** | Query/Seed `Plan`, `Subscription`, `UsageTracker`, `Invoice`, `Payment` | None | Working | Unauthenticated falls back to `demo@resumeiq.ai` or `db.query(User).first()` (`line 47` — leaks first user's billing!). |
| `POST` | `/api/billing/checkout` | Create checkout session | `get_current_user_optional` | **Broken** | Query `Plan` | **None (Mock)** | Simulated | Generates fake `stripe_sess_*` / `order_razorpay_*` IDs; never calls Stripe or Razorpay APIs. |
| `POST` | `/api/billing/verify-payment` | Activate paid subscription | `get_current_user_optional` | **Payment Bypass** | Update `User`, `Subscription`, Insert `Invoice`, `Payment` | **None (Mock)** | Simulated | **Critical Payment Bypass**: Blindly trusts client `plan_id`, `provider`, `payment_id` with zero gateway verification or idempotency check! |
| `POST` | `/api/billing/downgrade` | Downgrade to free | `get_current_user_optional` | **Broken** | Update `Subscription`, `User` | None | Partial | Ignores target plan (always cancels immediately to `free`); does not cancel external Stripe/Razorpay subscription. |
| `POST` | `/api/billing/cancel` | Cancel subscription | `get_current_user_optional` | **Broken** | Update `Subscription`, `User` | None | Partial | Updates DB only; no Stripe/Razorpay API call. |
| `POST` | `/api/billing/simulate/failed-payment` | Simulate payment failure | `get_current_user_optional` | **Unguarded Test Route** | Update `Subscription`, Insert `Payment`, `Invoice` | None | Simulated | Exposed in production without dev-mode guard; mutates real DB records. |
| `POST` | `/api/billing/simulate/trial-expiration` | Simulate trial expiry | `get_current_user_optional` | **Unguarded Test Route** | Update `Subscription`, `User` | None | Simulated | Exposed in production without dev-mode guard. |
| `POST` | `/api/billing/webhook/stripe` | Stripe webhook receiver | Signature header | **Unverified** | **None** | None | Stub | Does not verify `Stripe-Signature` or parse/process any events. |
| `POST` | `/api/billing/webhook/razorpay` | Razorpay webhook receiver | Signature header | **Unverified** | **None** | None | Stub | Does not verify `X-Razorpay-Signature` HMAC or process any events. |

### K. AI Hiring Copilot (`backend/app/api/copilot.py`)
| Method | Route | Purpose | Auth | Authz | DB Ops | External | Status | Vulnerabilities & Required Improvements |
|---|---|---|---|---|---|---|---|---|
| `GET` | `/api/copilot/jobs` | List jobs w/ shortlist counts | **None** | **No Auth** | Query `JobDescription`, `Analysis`, `CandidateEvaluation` | None | Working | Zero auth; global data exposure across all tenants. |
| `GET` | `/api/copilot/candidates` | Filter/rank candidate evaluations | **None** | **PII Leak** | Query `Analysis`, `CandidateEvaluation`, `Resume`, `JobDescription`, `SkillGap` | None | Working | Zero auth; exposes candidate PII, emails, summaries globally. |
| `GET` | `/api/copilot/candidate/{analysis_id}` | Deep evaluation + questions | **None** | **PII Leak** | Query/Insert `CandidateEvaluation` | None (rule-based) | Working | Zero auth; mutates DB (`evaluate_candidate` inserts `CandidateEvaluation` on GET!) without auth. |
| `POST` | `/api/copilot/candidate/{analysis_id}/evaluate` | Force refresh evaluation | **None** | **No Auth** | Update `CandidateEvaluation` | None (rule-based) | Working | Zero auth; overwrites evaluation without auth. |
| `PUT` | `/api/copilot/candidate/{analysis_id}/stage` | Update pipeline stage & notes | **None** | **No Auth** | Update `CandidateEvaluation` | None | Working | **Critical**: Anyone unauthenticated can move candidates to `Offer`/`Rejected` and read/overwrite `recruiter_notes`! |
| `GET` | `/api/copilot/analytics` | Talent pool funnel & gap analytics | **None** | **No Auth** | Query `Analysis`, `CandidateEvaluation`, `SkillGap` | None | Working | Zero auth; `SkillGap` query (`copilot_service.py:474`) is **not filtered by `job_id`** even when `job_id` is passed! |
| `POST` | `/api/copilot/batch-evaluate` | Batch evaluate all analyses | **None** | **No Auth** | Query `Analysis`, Insert `CandidateEvaluation` | None | Working | Zero auth; ignores `min_score` if passed from frontend. |
