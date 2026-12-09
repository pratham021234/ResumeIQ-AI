# ResumeIQ AI — Security Audit (`SECURITY_AUDIT.md`)

**Audit Scope:** Full-stack authentication, authorization, object-level ownership, file handling, billing security, secrets management, CORS, input sanitization, and dependency posture.  
**Constraint:** No actual secret values are printed anywhere in this document.

---

## 1. Executive Security Verdict

**LAUNCH STATUS: BLOCKED.**  
ResumeIQ AI contains multiple **Critical** and **High** severity vulnerabilities that allow complete unauthenticated access to all candidate resumes and PII, account/plan takeover, arbitrary file writes/deletions, and unpaid subscription activation.

---

## 2. Vulnerability Register

### CRITICAL Severity

| ID | Category | Affected Files & Lines | Evidence & Exploit Vector | Remediation |
|---|---|---|---|---|
| **SEC-01** | **Authentication Bypass via Silent Demo Fallback** | `backend/app/api/deps.py:18-30` | `get_current_user_optional` returns `demo@resumeiq.ai` whenever no token is sent, the JWT is invalid/expired, or the user ID is not found. Almost all API endpoints (`resumes.py`, `jobs.py`, `analysis.py`, `ai.py`, `dashboard.py`, `billing.py`) depend on this instead of `get_current_user`. | Replace `get_current_user_optional` with strict `get_current_user` on all user/recruiter endpoints; remove invalid-token fallback completely. |
| **SEC-02** | **Public Static Exposure of Uploaded Resumes & Reports** | `backend/main.py:57-58` | `app.mount("/uploads", StaticFiles(directory=settings.UPLOAD_DIR), name="uploads")` serves every uploaded PDF/DOCX/TXT resume (including 39 files currently in `backend/uploads/`) and PDF report without authentication. | Remove `StaticFiles` mount for `uploads/`; store files in private object storage (S3/Supabase private bucket) and serve via short-lived signed URLs or authenticated streaming endpoints after ownership verification. |
| **SEC-03** | **Unauthenticated Recruiter & Copilot APIs (Global PII Leak)** | `backend/app/api/copilot.py` (all 7 routes), `backend/app/api/recruiter.py:222-322, 586-749`, `backend/app/api/reports.py:13-59`, `backend/app/api/analysis.py:314-326`, `backend/app/api/jobs.py:47-67` | Zero `Depends(get_current_user)` on these routes. Any anonymous internet caller can read candidate names, emails, phones, `raw_resume` text, recruiter notes, export CSV/PDF leaderboards, download analysis PDFs, mutate hiring stages/decisions (`PUT /copilot/candidate/{id}/stage`), and delete any job (`DELETE /recruiter/jobs/{id}`, `DELETE /jobs/{id}`). | Require JWT authentication, role verification (`is_recruiter` / org role), and organization/tenant scoping on every route. |
| **SEC-04** | **Broken Object-Level Authorization (IDOR) Across All User Resources** | `backend/app/api/resumes.py:106-227`, `analysis.py:115-164, 314-326`, `ai.py:31-36, 123-128`, `jobs.py:47-67`, `reports.py:13-59` | Endpoints query by `resume_id`, `job_id`, or `analysis_id` directly (`filter(Resume.id == resume_id)`) without checking `resource.user_id == current_user.id`. Furthermore, list queries (`resumes.py:101`, `jobs.py:42`, `analysis.py:298`, `ai.py:168`, `dashboard.py:21`) include `OR user_id IS NULL`, leaking unowned rows to every user. `dashboard.py:36,66-97` aggregates across ALL users globally. | Enforce `resource.user_id == current_user.id` (or `org_id == current_user.org_id`) on every read, update, duplicate, delete, and child-resource reference; make `user_id` non-nullable (`nullable=False`). |
| **SEC-05** | **Payment Verification Bypass & Free Plan Escalation** | `backend/app/api/billing.py:201-224, 259-306`, `backend/app/services/billing_service.py:244-337`, `backend/app/api/auth.py:22`, `backend/app/api/recruiter.py:175-199` | 1) `POST /api/billing/verify-payment` activates `pro` or `recruiter` plans for any arbitrary `payment_id` without calling Stripe or Razorpay. 2) Webhook handlers (`/webhook/stripe`, `/webhook/razorpay`) ignore signatures and payloads. 3) `POST /api/auth/signup` grants `plan="pro"` for free (`auth.py:22`). 4) `POST /api/recruiter/auth/login` promotes any user to `is_recruiter=True` (`recruiter.py:175-177`). 5) `POST /api/recruiter/auth/signup` grants `plan="enterprise"` and `is_recruiter=True` for free. | Verify Stripe Checkout/PaymentIntent and Razorpay HMAC signatures server-side; activate plans **only** via verified webhook events or verified gateway lookups; default signup to `plan="free"`, `is_recruiter=False`; remove auto-promotion on login. |
| **SEC-06** | **Path Traversal via Unsanitized Upload Filenames** | `backend/app/api/resumes.py:42-44`, `backend/app/api/recruiter.py:351-353` | `safe_filename = f"{uuid.uuid4().hex}_{file.filename}"` and `os.path.join(settings.UPLOAD_DIR, safe_filename)` use raw `file.filename` without `os.path.basename` or sanitization. A crafted filename containing `../` or OS path separators could write outside `UPLOAD_DIR` (or fail unexpectedly on Windows/Linux). | Strip directory components (`Path(filename).name`), allow only `[A-Za-z0-9._-]`, store files strictly by UUID key (`{uuid}{ext}`), and validate resolved path stays within `UPLOAD_DIR`. |
| **SEC-07** | **Plaintext Password Fallback in `verify_password`** | `backend/app/core/security.py:18-20` | `except Exception: return plain_password == hashed_password` — if `hashed_password` is malformed or non-bcrypt (e.g., `"hash"` or manually inserted/migrated string), bcrypt raises `ValueError` and `verify_password` accepts plaintext equality! | Remove the `except` plaintext fallback immediately; return `False` on invalid hash formats. |
| **SEC-08** | **Next.js Framework Critical Security Vulnerability** | `frontend/package.json` (`next: 16.4.0`) | `npm run build` explicitly halted with `SecurityFatalError: Your version of Next.js is affected by a known security vulnerability.` | Upgrade `next` and `eslint-config-next` to the latest patched 16.x release (in Phase 1). |

---

### HIGH Severity

| ID | Category | Affected Files & Lines | Evidence & Exploit Vector | Remediation |
|---|---|---|---|---|
| **SEC-09** | **Production Demo Login & Billing Simulation Endpoints Active** | `backend/app/api/auth.py:43-50`, `recruiter.py:122-148`, `billing.py:259-291` | `/auth/demo-login`, `/recruiter/auth/demo-login`, `/billing/simulate/failed-payment`, and `/billing/simulate/trial-expiration` are enabled regardless of `ENVIRONMENT`. Anyone can mint a valid `pro` or `enterprise` recruiter JWT in production or corrupt subscription state. | Gate all demo/simulation endpoints behind `ENVIRONMENT != "production"` AND explicit `ENABLE_DEMO_MODE=true`; disable seeded demo passwords (`password123`) in production. |
| **SEC-10** | **Unauthenticated & Unmetered AI Endpoints (Cost / Quota Abuse)** | `backend/app/api/ai.py:88-108` | `POST /api/ai/improve-bullet` and `POST /api/ai/rewrite` require zero authentication and perform zero usage metering or rate limiting, allowing anonymous attackers to burn Gemini API quota/budget. | Require `get_current_user`, enforce plan/quota limits, and add per-user + per-IP rate limiting. |
| **SEC-11** | **Unauthenticated `billing/overview` First-User Fallback** | `backend/app/api/billing.py:44-49` | If `demo@resumeiq.ai` is absent in DB, `billing/overview` falls back to `db.query(User).first()`, exposing the first registered user's invoices, payments, and subscription details to any anonymous caller. | Remove fallback; require `get_current_user`. |
| **SEC-12** | **No Rate Limiting Anywhere** | `backend/main.py`, `backend/app/core/config.py:83` | `RATE_LIMIT_PER_MINUTE` is defined in `config.py` and `.env.example`, but never wired into FastAPI middleware or dependencies. Auth endpoints (`/login`, `/signup`), AI endpoints, and bulk upload are completely unthrottled. | Implement Redis-backed sliding-window rate limiting on auth, upload, AI, and webhook routes. |
| **SEC-13** | **CSV Formula Injection in Recruiter Export** | `backend/app/api/recruiter.py:689-706` | Candidate names, emails, roles, and notes are written directly to CSV (`csv.writer`) without prefixing cells starting with `=`, `+`, `-`, `@`, `\t`, or `\r`. Malicious resume text/filenames can execute formulas when opened in Excel. | Sanitize/escape formula-triggering prefixes on all string cells before CSV serialization. |
| **SEC-14** | **File Upload Validation Gaps & DoS Risk** | `backend/app/api/resumes.py:25-40`, `recruiter.py:325-366` | `resumes.py` checks only filename extension (not magic bytes/PDF structure) and reads entire file into RAM (`await file.read()`); `recruiter.py` (`/screen-batch`) checks **neither file extension nor per-file/total upload size** for up to 100 files! | Enforce streaming size limits, magic-byte validation (`%PDF-`, ZIP/OOXML headers), and sandboxed/async worker parsing (Celery/ARQ). |
| **SEC-15** | **ReportLab PDF HTML/XML Markup Injection** | `backend/app/services/pdf_report_service.py:95-97, 194, 309-321` | Unescaped user/resume strings (`resume_name`, `job_title`, `cand_info`, `strengths`) are interpolated into ReportLab `Paragraph("<b>...</b>")` XML markup. Crafty `<` or `&` or `<para>` tags in resumes can crash PDF rendering (500 error) or inject ReportLab tags. | Escape all dynamic values with `xml.sax.saxutils.escape()` before passing to `Paragraph()`. |

---

### MEDIUM Severity

| ID | Category | Affected Files & Lines | Evidence & Remediation |
|---|---|---|---|
| **SEC-16** | **JWT Lifecycle Gaps (No Refresh, No Revocation, Secret Mismatch)** | `backend/app/core/security.py:22-36`, `config.py:136-138` | 24-hour long-lived access tokens (`1440` min) with no refresh token rotation, no `jti`/token blacklist on logout or password change, and `security.py` reads `settings.SECRET_KEY` instead of `settings.effective_jwt_secret` (diverges if `JWT_SECRET` is set). |
| **SEC-17** | **No Password Reset / Email Verification / Account Lockout** | `backend/app/api/auth.py` | Missing password reset flow, email verification, and password strength validation (`UserCreate.password` accepts 1-char passwords). |
| **SEC-18** | **Production Config Validation Incomplete** | `backend/app/core/config.py:159-218` | `validate_settings` only checks 4 hardcoded `SECRET_KEY` strings; does not check minimum entropy, does not reject mock Stripe/Razorpay keys in production, and does not enforce PostgreSQL over SQLite in production. |
| **SEC-19** | **Duplicate `file_path` Deletion Hazard** | `backend/app/api/resumes.py:167, 212-216` | `duplicate_resume` copies `source.file_path` without copying the file; deleting either resume deletes the physical file on disk via `os.remove`, breaking the other copy. |
| **SEC-20** | **Client-Side `localStorage` JWT Storage & CSRF Posture** | `frontend/src/lib/api.ts:40-56` | JWT stored in `localStorage` (vulnerable to any future XSS); migrating to `HttpOnly; Secure; SameSite=Lax` cookies with CSRF tokens is recommended. |
| **SEC-21** | **Hardcoded Default Dev Secret & Seeded Credentials** | `backend/app/core/config.py:74`, `seed_data.py:91,323,568`, `recruiter.py:134,156` | Hardcoded `"password123"` for `demo@resumeiq.ai` and `recruiter@resumeiq.ai` auto-seeded on startup in `main.py` regardless of `ENVIRONMENT`. |
| **SEC-22** | **Frontend `encodeURI` CSV Export & Unauthenticated `window.open` Exports** | `frontend/src/app/copilot/page.tsx:184`, `reports/page.tsx:41`, `recruiter/page.tsx:246` | PDF/CSV exports open URLs in new browser tabs without `Authorization` headers, forcing backend export endpoints to be unauthenticated today. Must switch to authenticated `fetch()` -> `Blob` download or short-lived signed download tokens. |

---

## 3. Dependency & Secrets Hygiene

- **Secrets Management**: `.env`, `backend/.env`, and `frontend/.env.local` are excluded in `.gitignore`, and no real API keys were found hardcoded in source files. However, mock Stripe/Razorpay strings (`sk_test_mock_stripe_key_resumeiq`, `rzp_test_mock_key_resumeiq`, etc.) are hardcoded defaults in both `backend/app/core/config.py:91-96` and `frontend/src/lib/env.ts:84-85`.
- **SQL Injection**: All primary ORM queries in `backend/app/api/` use SQLAlchemy parameterized expressions (no raw SQL string interpolation found). `migrate_db.py` uses static DDL strings.
- **CORS**: `backend/main.py:39-54` restricts `allow_origins` to explicit origins (not `*`), **but** unconditionally includes `http://localhost:3000` and `http://127.0.0.1:3000` even in `ENVIRONMENT=production` alongside `allow_credentials=True` and `allow_methods=["*"]`. Remove localhost origins in production.
- **Logging**: No structured logger is configured (`LOG_LEVEL` in `config.py` is unused); errors are either swallowed silently or printed to stdout/returned in HTTP 500 `detail=str(e)` (`resumes.py:226` leaks raw exception details to clients).
- **Frontend Dependency Vulnerabilities**: `next@16.4.0` triggered a fatal security advisory during `next build` (`SecurityFatalError`). See `TEST_RESULTS.md` for `npm audit` findings.
