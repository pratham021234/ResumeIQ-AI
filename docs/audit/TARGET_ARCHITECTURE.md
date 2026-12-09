# ResumeIQ AI — Target Production SaaS Architecture (`TARGET_ARCHITECTURE.md`)

**Objective:** Define a commercially viable, secure, multi-tenant Career Intelligence (B2C) and Recruitment (B2B) SaaS architecture building on ResumeIQ AI's verified deterministic scoring, parsing, and PDF engines.

---

## 1. Architectural Principles

1. **Zero-Trust Auth & Strict Tenant Isolation**: Every non-public endpoint enforces authenticated identity (`user_id`) and tenant/workspace context (`organization_id`), with mandatory DB-level ownership scoping.
2. **Deterministic Core + Grounded AI Layer**: Keep the deterministic ATS scoring engine as the reproducible backbone; wrap all LLM operations with strict JSON schemas, evidence verification (anti-hallucination validator), prompt versioning, and token/cost telemetry.
3. **Fail-Closed Error Handling**: Never silently substitute fake demo resumes/analyses/scores when an API returns `401`, `403`, `429`, or `500`. Surface actionable UI states (paywall modal, auth redirect, retry banner).
4. **Async Processing for Heavy Workloads**: Move 1–100 bulk resume parsing, LLM tailoring/evaluations, and PDF generation off synchronous HTTP request threads onto background workers.
5. **Private Object Storage**: Store resumes and generated PDFs in private S3 / Supabase Storage buckets accessed only via backend authorization + short-lived pre-signed URLs.

---

## 2. Target System Topology

```mermaid
flowchart LR
    Client["Next.js 16.5+ App Router (SSR + Client)"] -->|"HTTPS + HttpOnly Cookie / Bearer"| Gateway["FastAPI API Service"]
    Gateway -->|"Auth / RBAC / Rate Limit (Redis)"| Auth["Auth & Tenant Middleware"]
    Gateway -->|"Sync Read/Write"| PG[("PostgreSQL 16 + Alembic")]
    Gateway -->|"Private Presigned URLs"| Storage[("Private Object Storage (S3 / Supabase)")]
    Gateway -->|"Enqueue Jobs"| Queue[("Redis / ARQ or Celery")]
    Queue --> Worker["Async Worker Pool"]
    Worker -->|"Parse + Deterministic ATS"| Engine["Scoring & Parser Engine"]
    Worker -->|"Grounded Prompts + Usage Log"| LLM["Gemini / LLM Gateway"]
    Worker -->|"ReportLab"| Storage
    Worker --> PG
    Stripe["Stripe / Razorpay"] -->|"Verified Webhooks"| Gateway
```

---

## 3. Core Subsystems Design

### A. Identity, Auth & Multi-Tenancy
- **B2C Users**: Email/password (Argon2id or bcrypt, no plaintext fallback), email verification, password reset tokens, optional Google OAuth, short-lived JWT access tokens (15–30 min) + rotating `HttpOnly` refresh tokens stored hashed in `user_sessions`.
- **B2B Organizations**: `Organization` + `OrganizationMember` (`owner`, `admin`, `recruiter`, `hiring_manager`, `viewer`) + `OrganizationInvitation`. All recruiter jobs, candidates, batch screenings, and copilot evaluations belong to an `organization_id`.
- **Demo Mode**: Strictly isolated to `ENVIRONMENT=development` or a read-only sandbox tenant with zero access to real user data.

### B. Storage & File Security
- Remove `StaticFiles` `/uploads` mount completely.
- Upload flow: validate extension + MIME + magic bytes + streaming byte size limit -> malware/MIME check -> store under `{env}/{tenant_id}/{uuid}.{ext}` in private S3/Supabase Storage -> parse via PyMuPDF/`python-docx` -> serve downloads via authenticated API or 60-second signed URLs.

### C. Grounded AI Pipeline & Metering
- **Prompt Registry**: Versioned prompt templates (`prompts/bullet_v1.py`, `tailor_v1.py`, etc.) with structured JSON output (`google-genai` `response_schema`).
- **Truthfulness Guardrail**:
  - Extract numeric entities, companies, degrees, and skills from source resume.
  - Diff LLM output against source entities: block/flag newly invented percentages, dollar amounts, dates, or unverified skills not present in source resume.
  - Eliminate hardcoded software-only fallbacks (`_tailor_rule_based`); when LLM is unavailable, return explicit `503 AI Service Temporarily Unavailable` (or clearly labeled deterministic verb-polishing that never adds fake skills/projects).
- **AI Telemetry**: Record `ai_usage_logs` (user, org, model, prompt_version, input_tokens, output_tokens, cost_usd, latency_ms) on every call.

### D. Production Billing & Entitlements
- **Gateways**: Real `stripe` SDK (Checkout Sessions + Customer Portal + Webhooks) and `razorpay` SDK (Orders/Subscriptions + HMAC signature verification + Webhooks).
- **Single Source of Truth**: Subscriptions and entitlements update **only** via verified webhook handlers (`billing_webhook_events` idempotency table) or verified gateway server-to-server lookup.
- **Unified Pricing Catalog**: Align landing page, `/pricing`, `/billing`, and `plans` table (supporting both INR and USD currencies cleanly, plus monthly/annual intervals).
- **Atomic Usage Metering**: `usage_trackers` keyed by `UNIQUE(user_id, period_key)` (or `organization_id`) with atomic SQL increments (`analyses_used = analyses_used + 1`) checked inside transactions.

### E. Async Processing & Observability
- **Background Jobs**: ARQ / Celery + Redis for `/recruiter/screen-batch` (returning `202 Accepted` + `job_batch_id` with SSE/polling progress) and batch Copilot evaluations.
- **Observability**: Structured JSON logging (scrubbing PII/tokens), Sentry error tracking, PostHog product analytics (replacing the orphaned `analytics_events` table or moving telemetry cleanly), and `/health/live` + `/health/ready` (DB + Redis check).

---

## 4. API & Frontend Contract Alignment

- Generate OpenAPI schema from FastAPI -> TypeScript types (`openapi-typescript`) or maintain strictly synced DTOs so mismatches like `CandidateDetail.verified_skills` cannot recur.
- Enforce Next.js `middleware.ts` route protection for authenticated app sections (`/dashboard`, `/analyze`, `/resumes`, `/tailor`, `/editor`, `/cover-letter`, `/reports`, `/billing`, `/settings`, `/recruiter`, `/copilot`).
- Replace all `window.open(unauthenticatedUrl)` exports with authenticated blob fetches or signed download tokens.
