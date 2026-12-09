# ResumeIQ AI — Career Intelligence & Recruitment Platform

**Analyze resumes. Understand job requirements. Improve career documents. Make evidence-based hiring decisions.**

ResumeIQ AI is an AI-powered career intelligence and recruitment platform designed to help job seekers understand and improve their resumes while helping recruiters evaluate candidates through structured, explainable resume analysis.

The platform combines deterministic Applicant Tracking System (ATS) scoring, resume parsing, keyword intelligence, job-description matching, AI-assisted resume tailoring, cover-letter generation, bulk candidate screening and recruitment analytics.

Our vision is to build a unified platform that makes career development and recruitment more transparent, intelligent and accessible.

> **Development status:** Active development — Phase 1: Security Lockdown. ResumeIQ AI currently has a functional full-stack foundation, but it is not production-ready. Some workflows are partially implemented, and several security, billing, AI reliability and frontend issues are being addressed. See [Development Status](#-development-status) before using or deploying the application.

---

## Table of Contents

- [Product Vision](#-product-vision)
- [The Problem](#-the-problem)
- [What ResumeIQ AI Offers](#-what-resumeiq-ai-offers)
- [Platform Modules](#-platform-modules)
- [Candidate Experience](#-candidate-experience)
- [Recruiter Experience](#-recruiter-experience)
- [ATS Scoring Engine](#-ats-scoring-engine)
- [AI and Intelligence Layer](#-ai-and-intelligence-layer)
- [Technology Stack](#-technology-stack)
- [System Architecture](#-system-architecture)
- [Project Structure](#-project-structure)
- [Getting Started](#-getting-started)
- [Environment Configuration](#-environment-configuration)
- [Running the Application](#-running-the-application)
- [Testing](#-testing)
- [API Documentation](#-api-documentation)
- [Development Roadmap](#-development-roadmap)
- [Security and Privacy](#-security-and-privacy)
- [Known Limitations](#-known-limitations)
- [Contributing](#-contributing)
- [License](#-license)

---

## Product Vision

ResumeIQ AI aims to become a comprehensive career intelligence and recruitment ecosystem connecting two sides of the hiring process.

### For candidates

A platform that helps individuals:

- Understand how their resumes align with job descriptions.
- Identify missing skills and relevant keywords.
- Improve resume content without inventing experience.
- Tailor resumes for specific job opportunities.
- Generate job-specific cover letters.
- Track their career-document improvements.
- Make better-informed career decisions.

### For recruiters

A platform that helps hiring teams:

- Organize job requirements.
- Screen multiple resumes.
- Compare candidate qualifications.
- Identify relevant skills and experience.
- Organize candidate pipelines.
- Generate structured candidate reports.
- Understand recruitment-pipeline analytics.

### Long-term vision

A unified platform with:

- Career Intelligence.
- Resume Intelligence.
- Job Matching.
- AI-assisted Career Development.
- Recruitment Intelligence.
- Talent Analytics.
- Organization and Team Management.
- Subscription-based SaaS capabilities.

The objective is not to generate attractive resumes alone. It is to help people make better career decisions using structured information, explainable analysis and responsible AI.

---

## The Problem

### Problems faced by job seekers

- Resumes may not communicate relevant experience effectively.
- Different job descriptions require different resume emphasis.
- Important keywords may be missing.
- Candidates often do not understand why their resumes are not shortlisted.
- Generic resume templates do not necessarily address individual job requirements.
- Tailoring resumes and cover letters manually is time-consuming.

### Problems faced by recruiters

- Large volumes of resumes require manual review.
- Candidate comparisons can be inconsistent.
- Important skills may be difficult to identify quickly.
- Recruitment teams need structured evaluation workflows.
- Hiring managers need useful reports and pipeline visibility.

### Our approach

ResumeIQ AI combines document processing, deterministic scoring, keyword analysis and AI-assisted workflows to make resume evaluation and career-document improvement more structured.

It is designed to support human decision-making, not replace it.

---

## What ResumeIQ AI Offers

| Capability | Description |
|---|---|
| Resume Analysis | Analyze uploaded resumes and extract structured information. |
| ATS Scoring | Evaluate resumes using a deterministic weighted scoring engine. |
| Keyword Intelligence | Identify relevant keywords and normalize technology synonyms. |
| Job Description Matching | Compare resume content against a supplied job description. |
| Resume Tailoring | Generate job-specific resume revisions. |
| Bullet Improvement | Assist with improving resume bullet points. |
| Cover Letter Generation | Generate job-oriented cover-letter content. |
| PDF Reports | Generate downloadable resume-analysis reports. |
| Recruiter Dashboard | Manage recruitment-oriented workflows. |
| Bulk Resume Screening | Process multiple resumes for candidate evaluation. |
| Candidate Evaluation | Display structured candidate information and evaluation results. |
| Hiring Analytics | Provide recruitment-pipeline and candidate-pool insights. |

Feature availability and maturity vary. Refer to the [feature status](#-development-status) below.

---

## Platform Modules

### 1. Resume Intelligence

The Resume Intelligence module is the foundation of ResumeIQ AI.

It processes uploaded resumes, extracts document content, identifies important information and evaluates resume quality.

Current capabilities include:

- PDF resume parsing.
- DOCX resume parsing.
- TXT document parsing.
- Text extraction.
- Email and phone extraction.
- LinkedIn and GitHub link extraction.
- Resume section identification.
- Basic formatting and layout-risk signals.
- Keyword identification.
- Skills analysis.
- Job-description comparison.
- Deterministic ATS scoring.

The system uses extracted resume information as the basis for analysis.

### 2. ATS Resume Analyzer

The ATS Analyzer evaluates a resume against a target job description.

It provides an explainable score based on multiple dimensions.

The current scoring engine uses the following weighted categories:

| Evaluation Category | Weight |
|---|---:|
| Resume Formatting | 20% |
| Keyword Match | 25% |
| Skills Match | 25% |
| Experience Relevance | 15% |
| Resume Quality | 10% |
| Education | 5% |
| **Total** | **100%** |

The scoring engine is deterministic: identical inputs and scoring configuration produce repeatable results.

Analysis is intended to help candidates identify improvement opportunities. Its score is not an official score from any third-party ATS and does not guarantee shortlisting.

### 3. Keyword and Skills Intelligence

ResumeIQ AI includes keyword extraction and synonym normalization.

Examples of technology aliases include:

| Keyword | Related Alias |
|---|---|
| Kubernetes | K8s |
| PostgreSQL | Postgres |
| Amazon Web Services | AWS |
| JavaScript | JS |
| Continuous Integration / Continuous Delivery | CI/CD |

The purpose is to recognize relevant terminology even when resumes and job descriptions use different naming conventions.

### 4. Resume Tailoring

Resume tailoring helps candidates adapt existing resume content to a particular job description.

The intended workflow is:

1. Select an existing resume.
2. Provide a target job description.
3. Analyze the requirements.
4. Identify relevant skills and experience already supported by the resume.
5. Generate suggested content improvements.
6. Review and edit the suggestions.
7. Save the resulting resume version.

**Truthfulness requirement:** Resume tailoring must preserve the candidate's actual experience. It must not invent skills, employers, qualifications, projects, achievements, dates or numerical results.

The existing tailoring implementation is undergoing reliability and hallucination-control improvements.

### 5. Resume Editor

The existing application includes a resume-editing workflow and backend resume update functionality.

The roadmap includes completing:

- Resume selection and loading.
- Structured editing.
- Bullet-point improvements.
- Resume version history.
- Persistent saving.
- Job-specific resume versions.
- ATS-friendly document exports.

A complete structured resume builder is planned, not yet implemented.

### 6. Cover Letter Generator

The cover-letter module is designed to generate job-specific cover letters using candidate and job information.

Planned capabilities include:

- Resume-aware generation.
- Job-description context.
- Editable generated content.
- Saved cover-letter history.
- Multiple writing styles.
- Export functionality.

The existing backend generation and persistence foundation requires further frontend integration and reliability work.

### 7. Recruiter Dashboard

ResumeIQ AI includes a recruiter-oriented dashboard with multiple workflow areas.

The existing interface includes:

- Job management.
- Candidate views.
- Bulk resume screening.
- Candidate evaluation.
- Recruitment reports.
- Hiring analytics.
- Recruiter settings interface.

Recruiter access and data isolation are currently being hardened. Do not use the existing recruiter functionality with real candidate data until those changes are complete.

### 8. Bulk Resume Screening

The bulk screening workflow is designed to process multiple candidate resumes against job requirements.

The existing implementation supports PDF, DOCX and TXT resume processing and deterministic evaluation.

The production roadmap includes:

- Asynchronous batch processing.
- Progress tracking.
- Candidate-level evaluation status.
- Structured screening reports.
- Organization-level access control.
- Secure document storage.
- Scalable processing workers.

### 9. AI Hiring Copilot

The recruiter-facing Copilot interface provides candidate-pipeline insights and structured evaluation views.

The existing Copilot service currently relies on deterministic templates and database-derived analytics rather than actual LLM-powered contextual synthesis.

Future development will introduce grounded AI-assisted insights, structured evidence and explainable recommendations.

### 10. Recruitment Analytics

The platform contains recruitment analytics foundations, including:

- Candidate score distributions.
- Recruitment-stage funnel information.
- Missing-skill frequency.
- Candidate-pool insights.
- Recruitment reporting.
- PDF leaderboard generation.

Additional analytics, organization-level reporting and reliable pipeline metrics are planned.

### 11. Reports and PDF Generation

ResumeIQ AI uses ReportLab to generate PDF documents.

Existing report-generation capabilities include:

- Individual resume-analysis reports.
- Recruiter candidate-leaderboard reports.

Further improvements include secure downloads, improved formatting, data validation and report-access authorization.

---

## Candidate Experience

The candidate-facing product is intended to provide a connected workflow rather than isolated AI tools.

**Planned end-to-end journey:**

1. Create an account.
2. Upload an existing resume.
3. Review extracted resume information.
4. Analyze the resume.
5. Add a target job description.
6. Review ATS and keyword analysis.
7. Improve resume content.
8. Generate a tailored resume.
9. Create a relevant cover letter.
10. Save document versions.
11. Track applications and career progress.

The application tracker and complete structured resume builder are planned expansions.

---

## Recruiter Experience

The recruiter-facing product is intended to support the hiring process from job creation to candidate evaluation.

**Planned end-to-end journey:**

1. Create or access a recruiter organization.
2. Create a job opening.
3. Define job requirements.
4. Upload candidate resumes.
5. Run bulk screening.
6. Review structured candidate evaluations.
7. Compare relevant qualifications.
8. Organize candidates into recruitment stages.
9. Generate recruitment reports.
10. Review hiring analytics.

Organization management, tenant isolation and secure recruiter permissions are part of the productionization roadmap.

---

## ATS Scoring Engine

One of the core technical components of ResumeIQ AI is its deterministic scoring engine.

Unlike a purely LLM-generated score, the scoring engine uses a defined weighted formula.

### Core characteristics

- Reproducible scoring.
- Explainable weighted dimensions.
- Resume and job-description comparison.
- Keyword matching.
- Skill matching.
- Synonym normalization.
- Resume formatting signals.
- Structured analysis results.

### Example evaluation dimensions

- Formatting quality.
- Keyword relevance.
- Skills alignment.
- Experience relevance.
- Resume content quality.
- Education relevance.

### Important distinction

The ResumeIQ score is an internal evaluation produced by ResumeIQ AI.

It is not:

- An official ATS score.
- A proprietary score from LinkedIn, Workday, Greenhouse or another recruitment platform.
- A guarantee of passing automated screening.
- A guarantee of receiving an interview or job offer.

---

## AI and Intelligence Layer

ResumeIQ AI uses Google's Gemini ecosystem through the Google GenAI Python SDK.

The intended AI architecture separates deterministic processing from generative capabilities.

### Deterministic components

- Resume parsing.
- Keyword extraction.
- Synonym normalization.
- Weighted ATS scoring.
- Structured evaluation.
- Database-backed analytics.

### Generative AI components

The application has an existing AI integration foundation for:

- Resume tailoring.
- Bullet-point improvement.
- Resume rewriting.
- Cover-letter generation.

These capabilities require further validation, structured output enforcement and evidence-grounding improvements.

### AI reliability principles

The production target includes:

1. No fabricated candidate experience.
2. No invented skills or qualifications.
3. No fabricated percentages or achievements.
4. No unsupported employment history.
5. Resume-grounded generation.
6. Structured output validation.
7. Explicit handling of unavailable AI services.
8. Versioned prompts.
9. AI usage and cost tracking.
10. Human review before accepting generated content.

When AI services are unavailable, the platform should communicate the failure clearly rather than silently returning fabricated content.

---

## Technology Stack

### Frontend

| Technology | Purpose |
|---|---|
| Next.js App Router | Frontend application framework |
| React | Component-based UI |
| TypeScript | Type safety |
| Tailwind CSS v4 | Styling |
| ESLint | Code quality and linting |

### Backend

| Technology | Purpose |
|---|---|
| Python 3.11 | Backend language |
| FastAPI | REST API framework |
| Uvicorn | ASGI server |
| SQLAlchemy | ORM and database interaction |
| Pydantic | Data validation and schemas |
| JWT | Token-based authentication foundation |
| Bcrypt | Password hashing foundation |

### Database and Storage

| Technology | Purpose |
|---|---|
| SQLite | Existing local development database |
| PostgreSQL | Target production relational database |
| SQLAlchemy ORM | Database models and queries |
| Local file storage | Existing document-storage implementation |
| S3-compatible / Supabase Storage | Planned private production storage |

### AI and Document Processing

| Technology | Purpose |
|---|---|
| Google Gemini | Generative AI integration |
| Google GenAI SDK | Gemini API communication |
| PyMuPDF | PDF text extraction |
| python-docx | DOCX processing |
| ReportLab | PDF report generation |
| Python NLP utilities | Keyword and text processing |

### Planned Infrastructure

- PostgreSQL.
- Alembic database migrations.
- Redis.
- ARQ or Celery background workers.
- Private object storage.
- Stripe.
- Razorpay.
- Sentry.
- PostHog.
- Transactional email integration.

These are target architecture components, not claims that every integration is currently operational.

---

## System Architecture

ResumeIQ AI currently uses a decoupled frontend and backend architecture.

```mermaid
flowchart TD
    U["Candidate / Recruiter"] --> FE["Next.js Frontend"]
    FE --> API["FastAPI REST API"]

    API --> AUTH["Authentication Layer"]
    API --> DB["SQLAlchemy ORM"]
    API --> PARSER["Resume Parser"]
    API --> ATS["Deterministic ATS Engine"]
    API --> AI["Gemini Integration"]
    API --> PDF["PDF Report Service"]

    DB --> SQLITE["SQLite Development Database"]
    PARSER --> ATS
    ATS --> DB
    AI --> DB
    PDF --> DB
```

### Target production architecture

The long-term architecture is designed around secure tenant isolation, asynchronous processing and private document storage.

```mermaid
flowchart TD
    CLIENT["Next.js Application"] --> API["FastAPI API Layer"]

    API --> AUTH["Authentication / RBAC"]
    AUTH --> PG[("PostgreSQL")]
    API --> STORAGE["Private Object Storage"]
    API --> REDIS[("Redis Queue")]
    REDIS --> WORKER["Background Workers"]

    WORKER --> PARSER["Resume Parsing"]
    WORKER --> ATS["ATS Scoring"]
    WORKER --> LLM["Grounded AI Services"]
    WORKER --> REPORTS["PDF Generation"]

    WORKER --> PG
    WORKER --> STORAGE

    PAYMENTS["Stripe / Razorpay"] --> WEBHOOK["Verified Webhooks"]
    WEBHOOK --> API
```

The production architecture will be introduced incrementally as the existing application is secured and validated.

---

## Project Structure

The following is a simplified representation of the repository.

```text
ResumeIQ-AI/
│
├── backend/
│   ├── app/
│   │   ├── ai/
│   │   ├── api/
│   │   ├── core/
│   │   ├── models/
│   │   ├── parsers/
│   │   ├── scoring/
│   │   └── services/
│   │
│   ├── tests/
│   ├── main.py
│   ├── requirements.txt
│   └── ...
│
├── frontend/
│   ├── src/
│   │   ├── app/
│   │   ├── components/
│   │   ├── lib/
│   │   └── types/
│   │
│   ├── public/
│   ├── package.json
│   └── ...
│
├── docs/
│   └── audit/
│       ├── CURRENT_STATE.md
│       ├── FEATURE_INVENTORY.md
│       ├── FRONTEND_AUDIT.md
│       ├── BACKEND_AUDIT.md
│       ├── SECURITY_AUDIT.md
│       ├── DATABASE_AUDIT.md
│       ├── AI_QUALITY_AUDIT.md
│       ├── BILLING_AUDIT.md
│       ├── TEST_RESULTS.md
│       ├── TARGET_ARCHITECTURE.md
│       ├── REBUILD_ROADMAP.md
│       └── KNOWN_ISSUES.md
│
└── README.md
```

---

## Getting Started

### Prerequisites

Install the following before running the application:

- Python 3.11.
- Node.js and npm.
- Git.
- A Google Gemini API key for AI functionality.

A local SQLite database is supported by the existing development implementation.

PostgreSQL, Redis and private object storage are part of the planned production architecture.

### 1. Clone the repository

```bash
git clone https://github.com/pratham021234/ResumeIQ-AI.git

cd ResumeIQ-AI
```

### 2. Backend setup

Open a terminal:

```bash
cd backend
```

Create a virtual environment:

```bash
python -m venv .venv
```

Activate it on Windows:

```powershell
.venv\Scripts\Activate.ps1
```

Activate it on macOS or Linux:

```bash
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Configure the backend environment variables using the configuration section below.

Start the backend:

```bash
uvicorn main:app --reload
```

The API will normally be available at:

```text
http://localhost:8000
```

### 3. Frontend setup

Open another terminal:

```bash
cd frontend
```

Install dependencies:

```bash
npm install
```

Configure the frontend environment variables.

Start the development server:

```bash
npm run dev
```

The frontend will normally be available at:

```text
http://localhost:3000
```

**Important:** The audited frontend dependency version has a critical security advisory, and the audited production build is blocked. Complete the security upgrade and verify the build before deploying or exposing the application publicly.

---

## Environment Configuration

Never commit API keys, passwords, tokens or production credentials.

### Backend environment

Create a `.env` file inside `backend/`.

Example configuration:

```env
# Application
APP_NAME=ResumeIQ AI
ENVIRONMENT=development
DEBUG=true

# Database
DATABASE_URL=sqlite:///./resumeiq.db

# Authentication
SECRET_KEY=replace-with-a-long-random-secret
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30

# Google Gemini
GEMINI_API_KEY=your-gemini-api-key
GEMINI_MODEL=gemini-2.5-flash

# CORS
CORS_ORIGINS=http://localhost:3000
```

Use the actual variable names and validation rules defined by the current backend settings implementation. Additional configuration may be required by individual services.

Do not use the example secret in a real environment.

### Frontend environment

Create the frontend environment file according to the existing frontend API configuration.

Example:

```env
NEXT_PUBLIC_API_URL=http://localhost:8000
```

Verify the API URL expected by `frontend/src/lib/env.ts` before running the application.

### Environment security

- Never commit `.env` files.
- Never expose server-side API keys through `NEXT_PUBLIC_*`.
- Use separate development and production credentials.
- Rotate credentials if they have been exposed.
- Do not reuse development secrets in production.

---

## Testing

Testing is an important part of the ResumeIQ AI development process.

### Backend tests

From the `backend/` directory:

```bash
python -m pytest tests/ -v
```

### Frontend type checking

From the `frontend/` directory:

```bash
npx tsc --noEmit
```

### Frontend linting

```bash
npm run lint
```

### Frontend production build

```bash
npm run build
```

### Verified audit baseline

The Phase 0 audit was completed on December 9, 2026.

| Verification | Audited Result |
|---|---|
| Backend Pytest | 37 passed |
| Environment Validation | 5 passed |
| Comprehensive Backend Audit | 40 passed |
| Frontend TypeScript | Passed |
| Frontend ESLint | Failed: 49 errors, 101 warnings |
| Frontend Production Build | Failed: Next.js security gate |
| Production Dependency Audit | Critical Next.js vulnerability |

Backend tests used isolated in-memory or scratch databases.

These are historical Phase 0 results, not a claim that the current development branch has passed the same checks. Re-run the tests after code changes.

---

## API Documentation

ResumeIQ AI uses FastAPI to expose backend functionality through REST APIs.

When the backend is running locally, interactive API documentation is normally available at:

- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`
- OpenAPI schema: `http://localhost:8000/openapi.json`

The API includes functional areas for:

- Authentication.
- Resume management.
- Resume analysis.
- AI-assisted operations.
- Job descriptions.
- Recruiter workflows.
- Candidate evaluation.
- Reports.
- Hiring Copilot.
- Billing.

**Security notice:** The current audited API has authentication and authorization vulnerabilities. Do not expose it publicly or use real candidate information until the security remediation is completed.

---

## Development Roadmap

ResumeIQ AI is being developed through controlled engineering milestones.

### Phase 0 — Product and Technical Audit

**Status: Completed**

- Repository inspection.
- Feature inventory.
- Frontend audit.
- Backend audit.
- Security assessment.
- Database assessment.
- AI quality assessment.
- Billing assessment.
- Test and build verification.
- Target architecture.
- Rebuild roadmap.

Documentation is available in `docs/audit/`.

### Phase 1 — Security Lockdown

**Status: In progress**

- Remove demo authentication fallback.
- Enforce strict JWT validation.
- Remove plaintext password fallback.
- Fix privilege escalation.
- Enforce authentication on protected routes.
- Implement object-level authorization.
- Secure uploaded resumes and reports.
- Prevent path traversal.
- Add rate limiting.
- Upgrade vulnerable frontend dependencies.
- Add security regression tests.

### Phase 2 — Database and SaaS Foundation

**Planned**

- PostgreSQL production configuration.
- Alembic migrations.
- Database integrity improvements.
- Organization and membership models.
- Role-based access control.
- Refresh-token management.
- Password reset and verification tokens.
- AI usage records.
- Billing webhook event records.

### Phase 3 — Frontend Reliability and Workflow Completion

**Planned**

- Resolve ESLint errors and warnings.
- Remove silent demo fallbacks.
- Align frontend and backend data contracts.
- Complete authentication guards.
- Repair resume editor persistence.
- Connect resume selection to analysis.
- Complete cover-letter integration.
- Repair recruiter signup.
- Unify pricing and billing presentation.
- Implement authenticated report downloads.

### Phase 4 — Grounded AI Intelligence

**Planned**

- Structured AI output.
- Versioned prompts.
- Evidence-based resume tailoring.
- AI truthfulness validation.
- Eliminate fabricated fallback content.
- Real contextual Hiring Copilot integration.
- Token and cost tracking.
- AI reliability monitoring.

### Phase 5 — Production Billing

**Planned**

- Official Stripe integration.
- Official Razorpay integration.
- Verified payment webhooks.
- Payment idempotency.
- Subscription lifecycle management.
- Refund handling.
- Server-side entitlement enforcement.
- Usage metering.

### Phase 6 — Scalable SaaS Infrastructure

**Planned**

- Private S3-compatible or Supabase object storage.
- Redis-backed background jobs.
- Asynchronous bulk screening.
- Progress tracking.
- Organization management.
- Team invitations.
- Recruiter RBAC.
- Observability and monitoring.
- Expanded automated test coverage.

### Phase 7 — Product Expansion

**Planned**

- Structured Resume Builder.
- Career Application Tracker.
- Saved resume versions.
- Cover-letter history.
- Email notifications.
- Customer support workflows.
- Advanced candidate and recruitment analytics.

Features such as a campus placement portal, external job aggregator, video interview studio and extensive enterprise ATS integrations will be considered after the core SaaS platform has been secured and validated.

---

## Development Status

The following table distinguishes verified existing functionality from incomplete or planned capabilities.

| Module | Current Status |
|---|---|
| PDF/DOCX/TXT Parsing | Implemented; improvements required |
| Deterministic ATS Scoring | Implemented and tested |
| Keyword Extraction | Implemented and tested |
| Synonym Normalization | Implemented and tested |
| Job Description Matching | Implemented; improvements required |
| Resume Analysis | Implemented; security and reliability fixes required |
| Resume Tailoring | Partially implemented; AI truthfulness fixes required |
| Resume Editor | Partially implemented |
| Resume Builder | Planned |
| Cover Letter Generator | Backend foundation exists; frontend integration incomplete |
| Recruiter Dashboard | Interface and backend workflows exist; security fixes required |
| Bulk Resume Screening | Implemented synchronously; production scalability work required |
| AI Hiring Copilot | Interface and deterministic analytics exist; real LLM synthesis planned |
| PDF Report Generation | Implemented; security and formatting improvements required |
| Application Tracker | Planned |
| Organization Management | Planned |
| Multi-Tenant Isolation | Not implemented |
| Production Billing | Not implemented; current billing is simulated |
| Private Cloud Storage | Planned |
| Background Processing | Planned |
| Email Verification and Password Reset | Planned |
| Production Monitoring | Planned |

---

## Security and Privacy

ResumeIQ AI processes documents that may contain personal information, employment history, contact details and other sensitive candidate data.

Security and privacy are therefore fundamental product requirements.

The production target includes:

- Strict authentication.
- Object-level authorization.
- Organization-level data isolation.
- Secure password hashing.
- Private document storage.
- Authenticated document access.
- Short-lived signed download URLs.
- Upload validation.
- Rate limiting.
- Verified payment webhooks.
- Audit logging.
- Sensitive-data redaction.
- Secure environment configuration.
- Controlled AI data processing.

### Current security status

The December 9, 2026 audit identified critical vulnerabilities, including authentication bypasses, public static file exposure, missing ownership checks and simulated payment verification.

These issues are being addressed during Phase 1 and subsequent milestones.

**Do not deploy the audited version publicly with real candidate data or payment credentials.**

If you discover a security vulnerability, avoid publishing sensitive details or candidate information in public issues. Report it privately to the project maintainer.

---

## Known Limitations

The current implementation has limitations that are important to understand:

1. Multi-tenant organization management is not yet implemented.
2. Production payment integrations are not operational.
3. The existing recruiter and Copilot APIs require authorization hardening.
4. Some frontend workflows still contain demonstration data or incomplete integrations.
5. Some AI fallback paths require truthfulness improvements.
6. Production PostgreSQL migrations are not yet implemented.
7. Private cloud storage is not yet integrated.
8. Background job processing is not yet implemented.
9. Frontend linting and the audited production build currently fail.
10. Existing ATS results should be treated as advisory rather than official hiring-system decisions.

The project is actively being improved to address these limitations.

---

## Contributing

Contributions, suggestions and technical feedback are welcome.

Before submitting a change:

1. Review the existing project architecture.
2. Keep changes focused and maintainable.
3. Avoid introducing fabricated candidate information.
4. Preserve deterministic scoring behavior unless a change is intentional and tested.
5. Add regression tests for bug fixes.
6. Avoid committing credentials or personal candidate data.
7. Run relevant backend and frontend checks.
8. Document changes that affect API contracts or database models.

### Suggested contribution workflow

```bash
git checkout -b feature/your-feature-name

# Make your changes

git add .

git commit -m "feat: describe your change"

git push origin feature/your-feature-name
```

Open a pull request with a clear description, implementation details and test results.

---

## License

A license has not yet been established for this repository.

Until a license is added, all rights remain with the copyright holder. Do not assume the source code is available for unrestricted reuse or commercial redistribution.

---

## Project Information

**Project:** ResumeIQ AI

**Category:** Career Intelligence, Resume Analysis and Recruitment Technology

**Architecture:** Full-stack web application

**Frontend:** Next.js, React, TypeScript

**Backend:** Python, FastAPI

**Database:** SQLAlchemy with SQLite development support; PostgreSQL planned for production

**AI Integration:** Google Gemini

**Repository:** https://github.com/pratham021234/ResumeIQ-AI

**Maintainer:** Pratham Dhakate

---

## Building Better Career Decisions with Intelligence

ResumeIQ AI is being developed around a simple principle:

**Your experience should be represented accurately. Your skills should be understood clearly. Your hiring decisions should be supported by evidence.**

We aim to build a platform where candidates can communicate their capabilities more effectively and recruiters can evaluate talent more consistently.

The journey begins with reliable resume intelligence and grows into a complete career and recruitment ecosystem.

**ResumeIQ AI — Understand Your Resume. Improve Your Opportunities.**