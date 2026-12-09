# ResumeIQ AI — AI Quality & Reliability Audit (`AI_QUALITY_AUDIT.md`)

**Inspected Modules:**
- `backend/app/ai/gemini_service.py`
- `backend/app/ai/tailor_service.py`
- `backend/app/scoring/ats_scoring.py`
- `backend/app/scoring/keyword_extractor.py`
- `backend/app/services/copilot_service.py`
- `backend/app/api/recruiter.py` (`generate_ai_screening_summary`)

---

## 1. Deterministic ATS Scoring vs. LLM-Generated Content

| Dimension | Deterministic Engine (`ATSScoringEngine`, `keyword_extractor.py`) | Generative / "AI" Services (`AIService`, `ResumeTailorService`, `CopilotService`) |
|---|---|---|
| **Determinism** | **True** — 0.00 variance verified across 5 runs (`audit_backend_comprehensive.py`). Uses fixed weights (20/25/25/15/10/5) and regex/catalog matching. | **False / Mixed** — Gemini calls are non-deterministic (`temperature` unset); fallbacks are deterministic templates. |
| **LLM Dependency** | None (pure Python + regex + 67-keyword catalog + 27 synonym groups). | `AIService` & `ResumeTailorService` call Gemini (`google-genai`); **`CopilotService` and `recruiter.py` use ZERO LLM calls** despite being branded "AI Hiring Copilot" and "AI Screening Summary". |
| **Grounded in User Data?** | Yes, scores text extracted from the user's resume against the JD text—**except** `analysis.py:123-128` passes hardcoded dummy `contact_info` (`candidate@example.com`, `(555) 000-0000`) and dummy `detected_headers` when analyzing an existing `resume_id`! | **Often NO** in fallback paths (details below). |

---

## 2. Critical Truthfulness & Hallucination Findings

### A. `ResumeTailorService._tailor_rule_based` Fabricates Skills, Projects & Experience (`backend/app/ai/tailor_service.py:175-311`)
Despite its docstring claiming *"Does NOT invent fake metrics, fake companies, or fake credentials"*:
1. **Hardcoded Skills Overwrite (`lines 201-211`)**: `orig_skills` is read on line 201 and **immediately discarded**. `tailored_skills` unconditionally outputs:
   `Languages: Python, Go, TypeScript, SQL | Frameworks & Core: FastAPI, Django, Pydantic, SQLAlchemy... | Cloud & DevOps: Docker, Kubernetes, AWS, CI/CD Pipelines, GitHub Actions, Terraform`
   regardless of what is actually in the candidate's resume!
2. **Fabricated Years of Experience (`lines 189-190`)**: If regex `(\d+)\+?\s*years` does not match, it defaults to `"5+"` years (`years = "5+"`).
3. **Fabricated Project (`lines 250-255`)**: If `orig_sections.get("projects")` is empty, it injects a completely fabricated project: `"Cloud Platform Microservices Infrastructure — Architected asynchronous event-driven backend service in Python and FastAPI with Redis caching..."`.
4. **Fabricated Stack in Bullets (`lines 218-225`)**: Pattern `built rest apis` rewrites to `"Architected and deployed scalable REST APIs with FastAPI and PostgreSQL..."`, injecting `FastAPI` and `PostgreSQL` even if the user wrote APIs in Express/MongoDB!
5. **Artificially Inflated ATS Forecast (`line 102`)**:
   `expected_score = max(current_score + 10.0, min(95.0, raw_expected + 5.0))`
   Even if the tailored resume didn't actually improve by 10 points, the API guarantees at least `+10.0` points and pads `raw_expected` by `+5.0`, plus assigns fixed percentage attributions (`0.45`, `0.30`, `0.15`, `0.10`) in `reasoning` (`lines 107-112`).

### B. `AIService` Silent Mock / Template Fallbacks (`backend/app/ai/gemini_service.py`)
1. **Model Configuration Ignored**: `config.py:88` defines `GEMINI_MODEL = "gemini-1.5-flash"`, yet `gemini_service.py:47,135,188` and `tailor_service.py:337` hardcode `"gemini-2.5-flash"`.
2. **Silent Error Swallowing**:
   - `improve_bullet` (`lines 63-65`): `except Exception: pass` silently drops Gemini failures and runs a regex verb-replacer that appends generic boilerplate (`"supporting scalable application workflows and reliable release cycles"` or `"ensuring architectural resilience..."`).
   - `rewrite_section` (`lines 144-158`): On failure, returns `text + " (Optimized for ATS clarity and impact)"`!
   - `generate_cover_letter` (`lines 198-242`): On failure, returns a completely generic software-engineering cover letter (`"Dear Hiring Team at {company}... My hands-on experience in full-stack architecture, API engineering, and automated testing..."`) that **never references the candidate's actual resume, skills, or background**, and leaves `[Your Name]\n[Contact Information]` placeholders!
3. **Frontend Also Returns Hardcoded Mock Outputs on Failure**:
   - `api.improveBullet` (`api.ts:271-279`) returns a hardcoded FastAPI/PostgreSQL bullet with a **fabricated `40%` metric** (`"optimizing response latency by 40%"`)!
   - `api.tailorResume` (`api.ts:320-323`) returns `DEMO_TAILOR_RESPONSE` (Alex Rivera's Stripe resume) regardless of what resume the user submitted!
   - `cover-letter/page.tsx:54-56` reverts to `DEFAULT_COVER_LETTER` (Alex Rivera).

### C. `CopilotService` (`backend/app/services/copilot_service.py`)
- Makes **0 LLM calls**; `executive_summary`, `decision_reasoning`, `strengths`, `concerns`, and all 4 `interview_questions` are template strings populated from `SkillGap` and score thresholds.
- `interview_questions[0]` (`lines 193-207`) always asks about `"high availability and low latency"` and `"microservices"` (defaulting to `"Python/Backend"` and `"PostgreSQL"` if no skills matched), even for non-backend or non-software roles.
- Hardcoded fallback defaults (`confidence_score = 88.0`, `rating = 4`, `education = "B.S. in Computer Science"` in `recruiter.py:104`, `copilot_service.py:36`) introduce bias/inaccuracy when fields are missing.

### D. `ATSScoringEngine` & `analysis.py` Bugs
1. **Re-Analyzing Stored Resumes (`analysis.py:123-128`)**: When `req.resume_id` is passed, `run_analysis` discards real extracted `contact_info` and `detected_headers` (because they aren't persisted as columns on `Resume`) and passes fake `["candidate@example.com"]`, `["(555) 000-0000"]`, and `["experience", "education", "skills"]`—meaning formatting checks for contact info and standard headers ALWAYS pass on re-analysis!
2. **Hardcoded Section Analysis (`analysis.py:32-75`)**: `build_analysis_response` overwrites/replaces section analysis with static boilerplate (`Education` score hardcoded `85.0`, `Certifications` hardcoded `80.0`, static `issues` and `recommendations` unrelated to the actual resume).
3. **Narrow Catalog (`keyword_extractor.py`)**: `TECH_KEYWORDS_CATALOG` only contains 67 software/cloud/data keywords. Resumes for non-software roles (marketing, finance, healthcare, design, PM, sales) receive poor/empty keyword extraction and fall back to title tokens.

---

## 3. Governance, Prompt Versioning, Cost & Privacy Assessment

| Criterion | Current State | Risk |
|---|---|---|
| **Prompt Versioning** | None. Prompts are inline f-strings in `gemini_service.py` and `tailor_service.py`. | Cannot A/B test, rollback, or audit prompt regressions. |
| **Token & Cost Tracking** | None. `response.usage_metadata` is never read or logged. Only a coarse counter `UsageTracker.ai_generations_used` exists (and isn't incremented for `/improve-bullet` or `/rewrite`). | Unbounded LLM cost exposure; impossible to compute unit economics per tier. |
| **Evidence / Grounding Checks** | None. No post-generation diff/entity verification checks whether LLM added numbers, dates, employers, degrees, or unverified skills. | Hallucinated metrics or skills can reach candidate resumes. |
| **Input Truncation & Injection** | `resume_text[:3500]`, `job_description[:2000]` raw f-string interpolation without prompt-injection delimiters or structured JSON output (`response_schema`). | Long resumes silently lose half their content; untrusted JD/resume text can inject prompt instructions; regex parsing (`IMPROVED:\s*...`) is brittle. |
| **PII & Data Protection** | Full raw resume text (name, email, phone, address) is sent to Gemini unredacted; no user consent toggle or PII scrubbing. | Privacy/GDPR exposure when sending candidate resumes uploaded by recruiters to third-party LLM APIs. |
| **Reproducibility** | Scoring engine is reproducible (0.00 variance). LLM outputs are not logged with model/seed/prompt metadata. | Cannot reproduce or audit past AI outputs. |
