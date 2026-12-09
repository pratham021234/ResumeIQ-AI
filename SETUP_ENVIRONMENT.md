# ResumeIQ AI — Environment Variables & Cloud Infrastructure Guide

Welcome to the **ResumeIQ AI** comprehensive environment configuration and DevOps manual. This guide documents the environment architecture, templates created, variable loading mechanics, local setup, and production deployment across Vercel, Railway, Render, Supabase, Stripe, Razorpay, and Google AI Studio.

---

## Table of Contents

1. [Environment Architecture & Templates Created](#1-environment-architecture--templates-created)
2. [Which Application Loads Each File](#2-which-application-loads-each-file)
3. [Required vs. Optional Variables](#3-required-vs-optional-variables)
4. [Integrations Not Yet Implemented](#4-integrations-not-yet-implemented)
5. [Quickstart: How to Copy and Setup Local Environment](#5-quickstart-how-to-copy-and-setup-local-environment)
6. [Obtaining API Keys and Credentials](#6-obtaining-api-keys-and-credentials)
7. [Production Deployment Setup](#7-production-deployment-setup)
   - [Vercel (Frontend)](#71-frontend-deployment-vercel)
   - [Railway / Render / Docker (Backend)](#72-backend-deployment-railway--render--docker)
   - [Supabase (Database & Storage)](#73-database-provisioning-supabase--managed-postgresql)
8. [Verifying Configuration Without Exposing Secrets](#8-verifying-configuration-without-exposing-secrets)
9. [Security and Git Safety Best Practices](#9-security-and-git-safety-best-practices)

---

## 1. Environment Architecture & Templates Created

The repository uses three designated environment template files matching the actual application architecture:

| Template File | Exact Relative Path | Purpose & Target Service |
| :--- | :--- | :--- |
| **Backend Template** | [`backend/.env.example`](file:///d:/ResumeIQ%20AI/backend/.env.example) | FastAPI backend service (Python). Contains database URIs, JWT secrets, Gemini AI keys, Stripe/Razorpay private keys, SMTP, and storage configs. |
| **Frontend Template**| [`frontend/.env.example`](file:///d:/ResumeIQ%20AI/frontend/.env.example) | Next.js web application (TypeScript/React). Contains `NEXT_PUBLIC_` client variables, public payment IDs, and client analytics tokens. |
| **Master Root Template**| [`.env.example`](file:///d:/ResumeIQ%20AI/.env.example) | Monorepo unified template covering both frontend and backend for root development or Docker orchestration. |

> [!IMPORTANT]
> All templates use safe placeholders (e.g. `replace_with_your_api_key`) and NEVER contain real credentials, usable tokens, or passwords.

---

## 2. Which Application Loads Each File

```
┌────────────────────────────────────────────────────────────────────────┐
│                        ResumeIQ AI Architecture                        │
├───────────────────────────────────┬────────────────────────────────────┤
│  Frontend Application (Next.js)   │  Backend Application (FastAPI)     │
│  Directory: frontend/             │  Directory: backend/               │
│                                   │                                    │
│  Loads:                           │  Loads:                            │
│  1. frontend/.env.local (Highest) │  1. backend/.env                   │
│  2. frontend/.env                 │  2. .env (Repository root)         │
│                                   │  3. System Environment Variables   │
│  Validated by:                    │                                    │
│  frontend/src/lib/env.ts          │  Validated by:                     │
│  (@/lib/env)                      │  backend/app/core/config.py        │
└───────────────────────────────────┴────────────────────────────────────┘
```

1. **FastAPI Backend (`backend/app/core/config.py`)**:
   Uses `python-dotenv` to automatically load from:
   - `backend/.env` (primary backend file)
   - `.env` (repository root fallback)
   - `.env.local`
   Variables are parsed into a type-safe Pydantic v2 `Settings` model.
2. **Next.js Frontend (`frontend/src/lib/env.ts`)**:
   Next.js natively loads:
   - `frontend/.env.local` (local overrides)
   - `frontend/.env`
   Client components can only access variables prefixed with `NEXT_PUBLIC_`. The centralized module `@/lib/env` validates variables and prevents leakage of server secrets.

---

## 3. Required vs. Optional Variables

### 3.1 Backend Variables (`backend/.env.example`)

| Variable Name | Status | Default / Local Value | Production Example / Notes |
| :--- | :--- | :--- | :--- |
| `PROJECT_NAME` | **OPTIONAL** | `ResumeIQ AI — AI-Powered ATS Resume Analyzer` | SaaS platform title |
| `ENVIRONMENT` | **REQUIRED** | `development` | `production` |
| `HOST` | **OPTIONAL** | `127.0.0.1` | `0.0.0.0` (Container / cloud binding) |
| `PORT` | **OPTIONAL** | `8000` | Injected by platform ($PORT) |
| `FRONTEND_URL` | **REQUIRED** | `http://localhost:3000` | `https://yourdomain.com` (CORS origin) |
| `CORS_ORIGINS` | **OPTIONAL** | `http://localhost:3000,http://127.0.0.1:3000` | Comma-separated production domains |
| `DATABASE_URL` | **REQUIRED** | `sqlite:///./resumeiq.db` | PostgreSQL URI (Supabase/Neon) |
| `DB_POOL_SIZE` | **OPTIONAL** | `5` | `10`–`20` connections |
| `DB_MAX_OVERFLOW`| **OPTIONAL** | `10` | `20` overflow connections |
| `DB_ECHO` | **OPTIONAL** | `false` | `false` |
| `SECRET_KEY` | **REQUIRED** | Random dev string | 256-bit cryptographically secure key |
| `JWT_SECRET` | **OPTIONAL** | Defaults to `SECRET_KEY` | 256-bit key |
| `ALGORITHM` | **OPTIONAL** | `HS256` | `HS256` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | **OPTIONAL** | `1440` (24 hours) | `1440` |
| `GEMINI_API_KEY` | **REQUIRED** | Required key | Google AI Studio key (`AIzaSy...`) |
| `GEMINI_MODEL` | **OPTIONAL** | `gemini-1.5-flash` | `gemini-1.5-flash` / `gemini-2.0-flash`|
| `ENABLE_RECRUITER_DASHBOARD` | **OPTIONAL** | `true` | `true` |
| `LOG_LEVEL` | **OPTIONAL** | `INFO` | `INFO` or `WARNING` |
| `UPLOAD_DIR` | **OPTIONAL** | `./uploads` | Persistent volume mount |
| `STORAGE_TYPE` | **OPTIONAL** | `local` | `local` or `supabase` |
| `MAX_FILE_SIZE_MB`| **OPTIONAL**| `10` | `10` (strict validation) |
| `STRIPE_SECRET_KEY`| **OPTIONAL in dev** | Mock key | Required if Stripe payments enabled |
| `STRIPE_PUBLISHABLE_KEY`| **OPTIONAL in dev** | Mock key | Required if Stripe payments enabled |
| `REDIS_URL` | **OPTIONAL in dev / REQUIRED in prod** | `redis://127.0.0.1:6379/0` | Shared Redis URL for multi-worker rate limiting |
| `RATE_LIMIT_ENABLED` | **OPTIONAL** | `true` | Enables/disables rate limiting middleware/deps |
| `RATE_LIMIT_STORAGE_BACKEND` | **OPTIONAL** | `auto` | `auto`, `redis`, or `memory` (dev/test only) |
| `RATE_LIMIT_FAIL_CLOSED` | **OPTIONAL** | `true` | Returns HTTP 503 if Redis storage fails in production |
| `RATE_LIMIT_ALLOW_IN_MEMORY_IN_PRODUCTION` | **OPTIONAL** | `false` | Must remain `false` on multi-worker production |
| `TRUSTED_PROXY_IPS` | **OPTIONAL** | `""` (empty) | Comma-separated proxy IPs/CIDRs trusted for `X-Forwarded-For` |
| `RATE_LIMIT_WINDOW_SECONDS` | **OPTIONAL** | `60` | Sliding window duration in seconds |
| `RATE_LIMIT_AUTH_PER_MINUTE` | **OPTIONAL** | `10` | Auth signup/login/demo-login requests per window |
| `RATE_LIMIT_UPLOAD_PER_MINUTE` | **OPTIONAL** | `15` | Resume upload/duplicate/analysis requests per window |
| `RATE_LIMIT_AI_PER_MINUTE` | **OPTIONAL** | `12` | AI tailor/improve/rewrite/cover-letter requests per window |
| `RATE_LIMIT_RECRUITER_BATCH_PER_MINUTE` | **OPTIONAL** | `10` | Batch screening and Copilot batch/re-evaluation limit |
| `RATE_LIMIT_EXPORT_PER_MINUTE` | **OPTIONAL** | `20` | Private document downloads and CSV/PDF export limit |
| `RATE_LIMIT_WEBHOOK_PER_MINUTE` | **OPTIONAL** | `60` | Billing mutations and Stripe/Razorpay webhooks limit |
| `RATE_LIMIT_PER_MINUTE` | **OPTIONAL** | `60` | Copilot candidate stage updates and fallback limit |
| `STRIPE_WEBHOOK_SECRET` | **OPTIONAL in dev** | Mock secret | Required for Stripe webhooks |
| `RAZORPAY_KEY_ID` | **OPTIONAL in dev** | Mock key | Required if Razorpay enabled |
| `RAZORPAY_KEY_SECRET` | **OPTIONAL in dev** | Mock secret | Required if Razorpay enabled |
| `RAZORPAY_WEBHOOK_SECRET`| **OPTIONAL in dev** | Mock secret | Required for Razorpay webhooks |
| `SUPABASE_URL` | **OPTIONAL** | Unset | Project URL (`https://xyz.supabase.co`)|
| `SUPABASE_ANON_KEY` | **OPTIONAL** | Unset | Client anonymous key |
| `SUPABASE_SERVICE_ROLE_KEY` | **OPTIONAL** | Unset | Server admin key (bypasses RLS) |
| `SUPABASE_BUCKET_NAME` | **OPTIONAL** | `resumes` | Storage bucket name |
| `POSTHOG_API_KEY` | **OPTIONAL** | Unset | PostHog project API key |
| `POSTHOG_HOST` | **OPTIONAL** | `https://us.i.posthog.com` | PostHog ingestion endpoint |
| `GA_MEASUREMENT_ID` | **OPTIONAL** | Unset | Google Analytics ID (`G-XXXXXXXXXX`) |
| `SENTRY_DSN` | **OPTIONAL** | Unset | Backend Sentry DSN |
| `SENTRY_ENVIRONMENT` | **OPTIONAL** | `development` | `production` |
| `SENTRY_TRACES_SAMPLE_RATE`| **OPTIONAL**| `0.1` | `0.1` (10% sampling) |
| `SMTP_HOST` | **OPTIONAL** | Unset | `smtp.resend.com` or `smtp.sendgrid.net`|
| `SMTP_PORT` | **OPTIONAL** | `587` | `587` (TLS) or `465` (SSL) |
| `SMTP_USER` | **OPTIONAL** | Unset | SMTP username / `resend` |
| `SMTP_PASSWORD` | **OPTIONAL** | Unset | SMTP API token |
| `RESEND_API_KEY`| **OPTIONAL** | Unset | Direct Resend token |
| `EMAIL_FROM` | **OPTIONAL** | `ResumeIQ AI <noreply@resumeiq.ai>` | Verified sender address |
| `ENCRYPTION_KEY`| **OPTIONAL** | Unset | 32-byte Base64 AES-256 key |
| `GOOGLE_CLIENT_ID`| **OPTIONAL** | Unset | Google OAuth client ID (Planned) |
| `GOOGLE_CLIENT_SECRET`| **OPTIONAL** | Unset | Google OAuth client secret (Planned) |

### 3.2 Frontend Variables (`frontend/.env.example`)

| Variable Name | Status | Default / Local Value | Production Example |
| :--- | :--- | :--- | :--- |
| `NEXT_PUBLIC_API_URL` | **REQUIRED** | `http://127.0.0.1:8000/api` | `https://api.yourdomain.com/api` |
| `NEXT_PUBLIC_SITE_URL`| **REQUIRED in Prod** | `http://localhost:3000` | `https://yourdomain.com` |
| `NEXTAUTH_SECRET` | **OPTIONAL** | Random dev secret | 32-byte Base64 session secret |
| `NEXTAUTH_URL` | **OPTIONAL** | `http://localhost:3000` | `https://yourdomain.com` |
| `NEXT_PUBLIC_STRIPE_PUBLISHABLE_KEY` | **OPTIONAL in dev** | Mock publishable key | Live publishable key (`pk_live_...`) |
| `NEXT_PUBLIC_RAZORPAY_KEY_ID` | **OPTIONAL in dev** | Mock key ID | Live key ID (`rzp_live_...`) |
| `NEXT_PUBLIC_SUPABASE_URL` | **OPTIONAL** | Unset | `https://your_project.supabase.co` |
| `NEXT_PUBLIC_SUPABASE_ANON_KEY` | **OPTIONAL** | Unset | Supabase anon key |
| `NEXT_PUBLIC_GA_ID` | **OPTIONAL** | Unset | Google Analytics ID (`G-XXXXXXXXXX`) |
| `NEXT_PUBLIC_POSTHOG_KEY` | **OPTIONAL** | Unset | PostHog public project token |
| `NEXT_PUBLIC_POSTHOG_HOST`| **OPTIONAL** | `https://us.i.posthog.com` | Ingestion endpoint |
| `NEXT_PUBLIC_SENTRY_DSN` | **OPTIONAL** | Unset | Frontend Sentry DSN |
| `NEXT_PUBLIC_GOOGLE_CLIENT_ID` | **OPTIONAL** | Unset | Google OAuth client ID (Planned) |

---

## 4. Integrations Not Yet Implemented

During the audit, the following integrations were checked against the current codebase:

1. **Google OAuth (`GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`)**:
   - **Status**: *Planned / Architectural preparation only.*
   - **Current Implementation**: The application currently uses custom email/password authentication with Bcrypt hashing and JWT bearer tokens (`/api/auth/login`, `/api/auth/signup`, `/api/auth/me`). Google OAuth is supported in configuration settings but does not have active OAuth2 callback routes yet.
2. **Redis Rate-Limiting Storage (`REDIS_URL`)**:
   - **Status**: *Active for rate limiting.*
   - **Current Implementation**: Uses Redis sliding-window counters when `REDIS_URL` is configured (required in `ENVIRONMENT=production` unless `RATE_LIMIT_ALLOW_IN_MEMORY_IN_PRODUCTION=true`). In development/test without `REDIS_URL`, uses a process-local in-memory sliding-window backend (not shared across multiple workers). Application response caching / background queues remain future phases.
3. **Direct Resend SDK**:
   - **Status**: *Supported via SMTP.*
   - **Current Implementation**: Email dispatch uses standard SMTP configuration (`SMTP_HOST=smtp.resend.com`, `SMTP_PORT=587`, `SMTP_USER=resend`, `SMTP_PASSWORD=<api_key>`).

---

## 5. Quickstart: How to Copy and Setup Local Environment

### On Windows (PowerShell):
```powershell
# In repository root:
Copy-Item backend/.env.example backend/.env
Copy-Item frontend/.env.example frontend/.env.local
```

### On Linux / macOS (Bash):
```bash
# In repository root:
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env.local
```

### Starting the Services:
```bash
# 1. Start Backend:
cd backend
python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload

# 2. Start Frontend:
cd ../frontend
npm run dev
```

---

## 6. Obtaining API Keys and Credentials

### 1. Google Gemini AI API Key
- **Where to obtain**: [Google AI Studio](https://aistudio.google.com/app/apikey)
- **Free Tier**: 15 requests/min, 1M tokens/min (Gemini 1.5 Flash).
- **Assigned to**: `GEMINI_API_KEY`

### 2. Stripe Payment Keys
- **Where to obtain**: [Stripe Dashboard](https://dashboard.stripe.com/test/apikeys)
- **Free Tier**: Unlimited test mode.
- **Assigned to**: `STRIPE_SECRET_KEY`, `STRIPE_PUBLISHABLE_KEY`, `STRIPE_WEBHOOK_SECRET`

### 3. Razorpay Payment Keys
- **Where to obtain**: [Razorpay Dashboard](https://dashboard.razorpay.com/app/keys)
- **Free Tier**: Unlimited test sandbox.
- **Assigned to**: `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET`

### 4. Supabase Database & Storage
- **Where to obtain**: [Supabase Dashboard](https://supabase.com/dashboard)
- **Free Tier**: 500 MB database, 1 GB file storage, 50k MAU.
- **Assigned to**: `DATABASE_URL` (under Database -> Connection String), `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`

### 5. Generating Cryptographic Secrets
Run in your terminal to generate high-entropy random keys:
```bash
# Generate 256-bit hex secret for SECRET_KEY / JWT_SECRET:
openssl rand -hex 32

# Generate 32-byte Base64 key for NEXTAUTH_SECRET or ENCRYPTION_KEY:
openssl rand -base64 32
```

---

## 7. Production Deployment Setup

### 7.1 Frontend Deployment (Vercel)
1. Import repository on [Vercel](https://vercel.com).
2. Set Root Directory to `frontend`.
3. Configure Environment Variables in Project Settings:
   - `NEXT_PUBLIC_API_URL` = `https://api.yourdomain.com/api`
   - `NEXT_PUBLIC_SITE_URL` = `https://yourdomain.com`
   - `NEXT_PUBLIC_STRIPE_PUBLISHABLE_KEY` = `pk_live_...`
   - `NEXT_PUBLIC_RAZORPAY_KEY_ID` = `rzp_live_...`
   - `NEXTAUTH_SECRET` = `[Generated 32-byte secret]`

### 7.2 Backend Deployment (Railway / Render / Docker)
1. Deploy from the `backend` directory.
2. Build Command: `pip install -r requirements.txt`
3. Start Command: `uvicorn main:app --host 0.0.0.0 --port $PORT --workers 4`
4. Set Environment Variables:
   - `ENVIRONMENT` = `production`
   - `FRONTEND_URL` = `https://yourdomain.com`
   - `CORS_ORIGINS` = `https://yourdomain.com,https://www.yourdomain.com`
   - `DATABASE_URL` = `postgresql://postgres.xxx:[PASSWORD]@aws-0-[REGION].pooler.supabase.com:6543/postgres?pgbouncer=true`
   - `SECRET_KEY` = `[Generated 256-bit secret]`
   - `REDIS_URL` = `redis://default:[PASSWORD]@[HOST]:6379/0` (or `rediss://...`)
   - `TRUSTED_PROXY_IPS` = `[Your reverse proxy / load balancer CIDR, e.g. 10.0.0.0/8]`
   - `GEMINI_API_KEY` = `AIzaSy...`
   - `STRIPE_SECRET_KEY` = `sk_live_...`
   - `STRIPE_WEBHOOK_SECRET` = `whsec_...`
   - `RAZORPAY_KEY_ID` = `rzp_live_...`
   - `RAZORPAY_KEY_SECRET` = `[Razorpay Secret]`

### 7.3 Database Provisioning (Supabase / Managed PostgreSQL)
1. Pass the PostgreSQL connection string in `DATABASE_URL`.
2. SQLAlchemy automatically provisions all schema tables on startup (`Base.metadata.create_all(bind=engine)`).

---

## 8. Verifying Configuration Without Exposing Secrets

Never print or log the raw values of secrets. You can safely verify that your environment is correctly configured using these methods:

### Method 1: Run the Automated Verification Suite
```bash
cd backend
python test_env_management.py
```
This script tests configuration loading, startup validation, CORS parsing, and security guardrails without outputting secret values.

### Method 2: Query the Health Endpoint
Start the backend and visit:
```
http://127.0.0.1:8000/health
```
A response of `{"status": "healthy", "service": "ResumeIQ Backend"}` confirms that the backend started and successfully validated all required variables.

### Method 3: Safe Masked Variable Inspection Script
To verify which variables are set without displaying secrets:
```bash
python -c "from app.core.config import settings; print('Environment:', settings.ENVIRONMENT); print('Database Type:', settings.DATABASE_URL.split(':')[0]); print('Gemini Key Configured:', bool(settings.GEMINI_API_KEY)); print('Secret Key Configured:', bool(settings.SECRET_KEY)); print('Stripe Secret Configured:', bool(settings.STRIPE_SECRET_KEY)); print('CORS Origins:', settings.parsed_cors_origins)"
```

---

## 9. Security and Git Safety Best Practices

1. **Exclusions in `.gitignore`**:
   The root `.gitignore` explicitly excludes:
   - `.env`
   - `.env.local`
   - `.env.*.local`
   - `backend/.env`
   - `frontend/.env.local`
   - `*.db` (SQLite database files)
   - `*.log`
2. **Never Commit Secrets**:
   Only `.env.example` template files with placeholders are tracked in git.
3. **Secret Rotation**:
   If a key is accidentally exposed, revoke and regenerate it immediately from its respective provider dashboard.
4. **Separation of Concerns**:
   Private backend secrets (`STRIPE_SECRET_KEY`, `GEMINI_API_KEY`, `DATABASE_URL`) must NEVER be prefixed with `NEXT_PUBLIC_` or imported into frontend client components.

---

## 10. Rate Limiting, Redis Storage, and Proxy Security

### 10.1 Protected Endpoint Groups & Default Limits (`RATE_LIMIT_WINDOW_SECONDS=60`)

| Group | Environment Variable | Default / Window | Key Policy | Protected Endpoints |
| :--- | :--- | :--- | :--- | :--- |
| **Auth** | `RATE_LIMIT_AUTH_PER_MINUTE` | `10` | Client IP | `POST /api/auth/signup`, `/api/auth/login`, `/api/auth/demo-login`, `/api/recruiter/auth/login`, `/api/recruiter/auth/signup`, `/api/recruiter/auth/demo-login` |
| **Uploads & Analysis** | `RATE_LIMIT_UPLOAD_PER_MINUTE` | `15` | Verified User (`15`) + IP ceiling (`45`) | `POST /api/resumes/upload`, `POST /api/resumes/{id}/duplicate`, `POST /api/analysis` |
| **AI Generation** | `RATE_LIMIT_AI_PER_MINUTE` | `12` | Verified User (`12`) + IP ceiling (`36`) | `POST /api/ai/tailor`, `/api/ai/improve-bullet`, `/api/ai/rewrite`, `/api/ai/cover-letter` |
| **Recruiter Batch & Copilot Compute** | `RATE_LIMIT_RECRUITER_BATCH_PER_MINUTE` | `10` | Verified User (`10`) + IP ceiling (`30`) | `POST /api/recruiter/screen-batch`, `POST /api/copilot/batch-evaluate`, `POST /api/copilot/candidate/{id}/evaluate` |
| **Exports & Document Downloads** | `RATE_LIMIT_EXPORT_PER_MINUTE` | `20` | Verified User (`20`) + IP ceiling (`60`) | `GET /api/reports/{id}/pdf`, `GET /api/resumes/{id}/download`, `GET /api/recruiter/candidates/{id}/resume`, `GET /api/recruiter/export/csv`, `GET /api/recruiter/export/pdf` |
| **Billing & Webhooks** | `RATE_LIMIT_WEBHOOK_PER_MINUTE` | `60` | Verified User + IP ceiling (`billing`) / IP (`webhook`) | `POST /api/billing/checkout`, `/verify-payment`, `/downgrade`, `/cancel`, `/simulate/*`, `/webhook/stripe`, `/webhook/razorpay` |
| **Pipeline Mutations** | `RATE_LIMIT_PER_MINUTE` | `60` | Verified User (`60`) + IP ceiling (`180`) | `PUT /api/copilot/candidate/{id}/stage` |

Ordinary read-only navigation, health checks (`GET /health`), dashboard stats (`GET /api/dashboard/stats`), and list views remain unthrottled.

### 10.2 Storage Backends: Development vs. Production

- **Production (`ENVIRONMENT=production`)**:
  - Shared Redis (`REDIS_URL`) is **required** at startup (`validate_settings`) so counters remain consistent across multiple Uvicorn/Gunicorn workers (`--workers 4`) and horizontal replicas.
  - Missing `REDIS_URL` or Redis connectivity/eval errors fail closed with **HTTP 503 Service Unavailable** and `Retry-After: 30` when `RATE_LIMIT_FAIL_CLOSED=true` (default), preventing silent bypass of production limits.
- **Development / Test (`ENVIRONMENT=development|test`)**:
  - Uses Redis if `REDIS_URL` is configured and reachable; otherwise falls back explicitly to `InMemoryRateLimitBackend`.
  - **Known Limitation**: Process-local in-memory counters are not shared across multiple worker processes or containers. Never rely on memory mode for multi-worker production (`RATE_LIMIT_ALLOW_IN_MEMORY_IN_PRODUCTION` must stay `false`).

### 10.3 Trusted Proxy Handling (`TRUSTED_PROXY_IPS`)

- Client IP extraction ignores `X-Forwarded-For` and `X-Real-IP` by default (`TRUSTED_PROXY_IPS=""`), using `request.client.host` directly so spoofed headers cannot bypass limits.
- When running behind a load balancer / reverse proxy (e.g., Nginx, Cloudflare, Railway, AWS ALB), set `TRUSTED_PROXY_IPS` to the proxy IPs/CIDRs (e.g., `TRUSTED_PROXY_IPS=10.0.0.0/8,172.16.0.0/12,127.0.0.1`). `X-Forwarded-For` is evaluated right-to-left, stripping trusted proxy hops and selecting the first untrusted client IP.

### 10.4 Tuning & Response Contract

- Operators can override any `RATE_LIMIT_*` or `RATE_LIMIT_WINDOW_SECONDS` variable without code changes.
- Rate-limited responses return HTTP `429 Too Many Requests` with `Retry-After`, `X-RateLimit-Limit`, `X-RateLimit-Remaining: 0`, `X-RateLimit-Reset`, and JSON body `{"detail": "...", "error": "rate_limit_exceeded", "retry_after": <seconds>}` without internal stack traces or Redis details.
