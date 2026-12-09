# ResumeIQ AI — Database Audit (`DATABASE_AUDIT.md`)

**ORM:** SQLAlchemy `2.1.3` (`declarative_base`)  
**Models File:** `backend/app/models/models.py` (18 models)  
**Database Connection:** `backend/app/core/database.py`  
**Migration Script:** `backend/migrate_db.py` (manual SQLite `ALTER TABLE` script; Alembic `1.20.1` is installed in `.venv` but unconfigured).

---

## 1. Existing Schema Inventory (`backend/app/models/models.py`)

### Summary of All 18 Tables

| # | Table | PK | Foreign Keys | Unique Constraints | Indexes | Tenant / Owner Column | Observed Row Count (`backend/resumeiq.db`) |
|---|---|---|---|---|---|---|---|
| 1 | `users` | `id` (String 36) | None | `email` | `email` | N/A (Root entity) | 4 |
| 2 | `resumes` | `id` (String 36) | `user_id -> users.id` | None | `user_id` | `user_id` (**nullable=True!**) | 43 |
| 3 | `resume_versions` | `id` (String 36) | `resume_id -> resumes.id` | None | `resume_id` | Via `resume` | 5 |
| 4 | `job_descriptions` | `id` (String 36) | `user_id -> users.id` | None | `user_id` | `user_id` (**nullable=True!**) | 6 |
| 5 | `analyses` | `id` (String 36) | `user_id -> users.id`, `resume_id -> resumes.id`, `job_id -> job_descriptions.id` | None | `user_id`, `resume_id`, `job_id` | `user_id` (**nullable=True!**) | 38 |
| 6 | `analysis_scores` | `id` (String 36) | `analysis_id -> analyses.id` | None | `analysis_id` | Via `analysis` | 281 |
| 7 | `keyword_matches` | `id` (String 36) | `analysis_id -> analyses.id` | None | `analysis_id` | Via `analysis` | 1 |
| 8 | `skill_gaps` | `id` (String 36) | `analysis_id -> analyses.id` | None | `analysis_id` | Via `analysis` | 115 |
| 9 | `resume_issues` | `id` (String 36) | `analysis_id -> analyses.id` | None | `analysis_id` | Via `analysis` | 1 |
| 10 | `recommendations` | `id` (String 36) | `analysis_id -> analyses.id` | None | `analysis_id` | Via `analysis` | 1 |
| 11 | `cover_letters` | `id` (String 36) | `user_id -> users.id`, `resume_id -> resumes.id`, `job_id -> job_descriptions.id` | None | `user_id` | `user_id` (**nullable=True!**) | 2 |
| 12 | `plans` | `id` (String 50) | None | PK | PK | Global catalog | 3 |
| 13 | `subscriptions` | `id` (String 36) | `user_id -> users.id` | None | `user_id` | `user_id` (`nullable=False`) | 15 |
| 14 | `invoices` | `id` (String 36) | `user_id -> users.id`, `subscription_id -> subscriptions.id` | `invoice_number` | `user_id` | `user_id` (`nullable=False`) | 22 |
| 15 | `payments` | `id` (String 36) | `user_id -> users.id`, `subscription_id -> subscriptions.id`, `invoice_id -> invoices.id` | None | `user_id` | `user_id` (`nullable=False`) | 22 |
| 16 | `usage_trackers` | `id` (String 36) | `user_id -> users.id` | **Missing `(user_id, month)` unique** | `user_id` | `user_id` (`nullable=False`) | 2 |
| 17 | `reports` | `id` (String 36) | `user_id -> users.id`, `analysis_id -> analyses.id` | None | `user_id`, `analysis_id` | `user_id` (**nullable=True!**) | 1 |
| 18 | `candidate_evaluations` | `id` (String 36) | `analysis_id -> analyses.id`, `job_id -> job_descriptions.id` | `analysis_id` | `analysis_id`, `job_id` | **None** | 38 |

*Note: `backend/resumeiq.db` also contains an orphaned 19th table `analytics_events` (31,027 rows) that has no corresponding SQLAlchemy model in `models.py`.*

---

## 2. Detailed Schema, Relationship & Integrity Findings

1. **Foreign Keys Disabled at SQLite Engine Level**:
   - `PRAGMA foreign_keys` returns `0` in both `backend/resumeiq.db` and `../resumeiq.db`. `app/core/database.py` does not register a SQLAlchemy `connect` listener to run `PRAGMA foreign_keys=ON`. As a result, DB-level FK constraints are never enforced locally.
2. **Nullable Tenant Ownership (`user_id`)**:
   - `Resume.user_id`, `JobDescription.user_id`, `Analysis.user_id`, `CoverLetter.user_id`, and `Report.user_id` all declare `nullable=True`. Combined with API filters `(Model.user_id == user_id) | (Model.user_id.is_(None))`, unowned rows leak across users.
   - `CandidateEvaluation` has no `user_id` or `organization_id` at all.
3. **Cascade & Deletion Risks**:
   - `User` has `cascade="all, delete-orphan"` on all 9 child collections, **except** `CoverLetter` has `resume_id` and `job_id` FKs without `ON DELETE SET NULL`. `resumes.py:203` manually nullifies `CoverLetter.resume_id`, whereas `jobs.py:65` (`delete_job_description`) and `recruiter.py:320` (`delete_recruiter_job`) delete `JobDescription` directly—which can fail with an FK IntegrityError in PostgreSQL if any `CoverLetter` references `job_id`, or if `CandidateEvaluation` references `job_id` via `backref="candidate_evaluations"` without `cascade="all, delete-orphan"`!
   - `Payment.invoice_id` FK has no `ON DELETE` behavior and `Invoice` has no relationship to `Payment`, risking orphan/FK errors on subscription deletion.
   - `Report.file_path` is deleted neither on `Report` deletion nor reliably when `Analysis` cascades.
4. **UsageTracker Concurrency & History Bug**:
   - `usage_trackers` has no unique constraint on `(user_id, month)` and `BillingService.get_or_create_usage` (`billing_service.py:107-130`) queries by `user_id` only and overwrites `month` in place—destroying historical monthly usage records and creating race conditions under concurrent requests.
5. **Timezone-Naive Datetimes on SQLite & Type Mismatches**:
   - Models use `DateTime` (without `timezone=True`) with `utc_now`, forcing `is_past()` hacks (`billing.py:27-32`) because SQLite returns naive datetimes.
   - `User.plan` defaults to `"free"` in model, `"pro"` in `auth.py:22`, `"enterprise"` in `recruiter.py:136,200`, and `"recruiter"` in `seed_data.py:93`. There is no FK or enum constraint linking `User.plan` / `Subscription.plan` to `plans.id`.
6. **Missing Composite Indexes**:
   - Common query patterns (`analyses(user_id, created_at)`, `analyses(job_id, overall_ats_score)`, `candidate_evaluations(job_id, stage)`, `subscriptions(user_id, status)`) lack composite indexes.
7. **Dual Database Files & Ad-Hoc Schema Drift**:
   - Running uvicorn from repo root vs `backend/` creates two separate SQLite files (`./resumeiq.db` and `backend/resumeiq.db`).
   - `migrate_db.py` hardcodes `db_path = "resumeiq.db"`, ignores PostgreSQL (`DATABASE_URL`), and does not even cover newer tables like `candidate_evaluations`.

---

## 3. Missing Entities Required for Production SaaS

To transform ResumeIQ AI into a multi-tenant B2C + B2B SaaS platform, the schema is missing:

1. **Identity & Security**:
   - `refresh_tokens` / `user_sessions` (token hash, device/IP, expires_at, revoked_at)
   - `password_reset_tokens` & `email_verification_tokens`
   - `oauth_accounts` (provider, provider_account_id, user_id)
2. **Multi-Tenant B2B Organizations**:
   - `organizations` (id, name, slug, billing_email, plan_id, seats_limit, created_at)
   - `organization_members` (id, organization_id, user_id, role: `owner|admin|recruiter|hiring_manager|viewer`, invited_at, joined_at)
   - `organization_invitations` (token, email, role, expires_at, accepted_at)
3. **Candidate Profiles & Consent / Data Retention (GDPR/Privacy)**:
   - `candidates` (org-scoped candidate entity separate from B2C `users`, with consent metadata, retention `expires_at`, anonymized/deleted flags)
   - `audit_logs` (actor_user_id, org_id, action, resource_type, resource_id, ip_address, metadata, created_at)
4. **Job Seeker Product Entities** (currently missing):
   - `job_applications` (Application Tracker: status, applied_at, notes, resume_version_id, job_id)
   - `resume_documents` / `resume_structured_profiles` (for a real Resume Builder)
   - `interview_sessions` / `interview_attempts` (for Interview Studio)
5. **AI Metering & Observability**:
   - `ai_usage_logs` (user_id, org_id, feature, model, prompt_version, input_tokens, output_tokens, estimated_cost_usd, latency_ms, fallback_used, created_at)
6. **Billing & Webhook Idempotency**:
   - `billing_webhook_events` (provider, event_id UNIQUE, event_type, payload, status, processed_at, error)
   - `checkout_sessions` (id, user_id/org_id, provider, external_session_id, plan_id, amount, status, expires_at)
7. **Support & Admin**:
   - `support_tickets` & `feature_flags`

---

## 4. Transitioning from `create_all` / `migrate_db.py` to Alembic

1. **Current Blocker**: `backend/main.py:23` calls `Base.metadata.create_all(bind=engine)` on every import, bypassing migration history, while `migrate_db.py` uses raw SQLite `PRAGMA table_info` + `ALTER TABLE`.
2. **Migration Path**:
   - `alembic==1.20.1` is already installed in `.venv` (add `alembic>=1.13.0` to `backend/requirements.txt`).
   - Initialize `backend/alembic/` (`alembic init alembic`), wire `env.py` to read `settings.DATABASE_URL` and `Base.metadata`, and enable `render_as_batch=True` for any remaining SQLite dev support.
   - Remove `Base.metadata.create_all(bind=engine)` and startup `seed_database()` from `backend/main.py` import path; move seeding to an explicit CLI command (`python -m app.cli seed`) and run `alembic upgrade head` in release/deploy hooks.
   - Provision PostgreSQL (with `psycopg2-binary` or `asyncpg`) as the sole staging/production database, and generate a clean baseline migration once schema changes are finalized.
