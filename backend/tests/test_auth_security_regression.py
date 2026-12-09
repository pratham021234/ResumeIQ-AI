"""
Phase 1, Step 1 — Authentication & Password Security Regression Tests.

Covers:
1. Unauthenticated requests rejected with 401 on protected endpoints.
2. Invalid tokens rejected with 401.
3. Expired tokens rejected with 401.
4. Malformed tokens rejected with 401.
5. Valid tokens authenticate the correct user.
6. User A cannot impersonate or access User B resources (403 / no param override).
7. Candidate signup creates a free, non-recruiter account.
8. Signup ignores/rejects client-supplied plan/recruiter escalation.
9. Recruiter login cannot promote a candidate account (returns 403, stays non-recruiter).
10. Plaintext and malformed password hashes cannot authenticate.
11. Valid bcrypt password hashes authenticate cleanly.
12. Invalid credentials return identical generic 401 messages without account enumeration.
13. Production mode disables demo-login and billing simulation endpoints (403).
14. Non-recruiter users receive 403 on recruiter and copilot endpoints.
"""

import uuid
from datetime import timedelta

import jwt
from fastapi.testclient import TestClient

from main import app
from app.api.deps import get_db
from app.core.config import settings
from app.core.security import create_access_token, get_password_hash, verify_password
from app.models.models import Analysis, JobDescription, Report, Resume, User


def _get_test_db():
    override = app.dependency_overrides.get(get_db)
    if override is None:
        raise RuntimeError("Test DB dependency override is not configured")
    gen = override()
    db = next(gen)
    return db, gen


def _signup_candidate(client: TestClient, email: str, password: str = "StrongPass123!", **extra):
    payload = {
        "email": email,
        "password": password,
        "full_name": extra.pop("full_name", "Candidate User"),
        **extra,
    }
    resp = client.post("/api/auth/signup", json=payload)
    assert resp.status_code == 200, resp.text
    return resp.json()


def _create_recruiter(email: str, password: str = "RecruiterPass123!") -> User:
    db, gen = _get_test_db()
    try:
        user = User(
            id=str(uuid.uuid4()),
            email=email.strip().lower(),
            hashed_password=get_password_hash(password),
            full_name="Verified Recruiter",
            plan="enterprise",
            is_recruiter=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user
    finally:
        try:
            next(gen)
        except StopIteration:
            pass


class TestProtectedEndpointAuthentication:
    PROTECTED_GET_ROUTES = [
        "/api/auth/me",
        "/api/resumes",
        "/api/resumes/nonexistent-id",
        "/api/jobs",
        "/api/jobs/nonexistent-id",
        "/api/analysis",
        "/api/analysis/nonexistent-id",
        "/api/ai/cover-letters",
        "/api/reports/nonexistent-id",
        "/api/reports/nonexistent-id/pdf",
        "/api/dashboard/stats",
        "/api/billing/overview",
        "/api/recruiter/jobs",
        "/api/recruiter/candidates",
        "/api/recruiter/candidates/nonexistent-id",
        "/api/recruiter/export/csv",
        "/api/copilot/jobs",
        "/api/copilot/candidates",
        "/api/copilot/analytics",
    ]

    def test_1_missing_token_rejected_on_protected_endpoints(self, client: TestClient):
        for route in self.PROTECTED_GET_ROUTES:
            resp = client.get(route)
            assert resp.status_code == 401, f"Expected 401 on GET {route}, got {resp.status_code}"

        protected_posts = [
            ("/api/jobs", {"title": "Eng", "company": "Co", "raw_text": "Python"}),
            ("/api/analysis", {"resume_id": "r1", "job_id": "j1"}),
            ("/api/ai/cover-letter", {"resume_id": "r1", "job_title": "Eng", "company": "Co", "job_description": "Build"}),
            ("/api/billing/checkout", {"plan_id": "pro", "provider": "stripe", "billing_cycle": "monthly"}),
            ("/api/billing/downgrade", None),
            ("/api/recruiter/jobs", {"title": "Eng", "company": "Co", "description": "Python"}),
            ("/api/copilot/batch-evaluate", {}),
        ]
        for route, body in protected_posts:
            resp = client.post(route, json=body) if body is not None else client.post(route)
            assert resp.status_code == 401, f"Expected 401 on POST {route}, got {resp.status_code}"

    def test_2_invalid_token_rejected(self, client: TestClient):
        wrong_secret_token = jwt.encode(
            {"sub": str(uuid.uuid4())},
            "completely-wrong-secret-key-at-least-32-chars",
            algorithm=settings.ALGORITHM,
        )
        for route in ["/api/auth/me", "/api/resumes", "/api/billing/overview", "/api/recruiter/jobs"]:
            resp = client.get(route, headers={"Authorization": f"Bearer {wrong_secret_token}"})
            assert resp.status_code == 401, f"Invalid signature accepted on {route}"

    def test_3_expired_token_rejected(self, client: TestClient):
        auth = _signup_candidate(client, "expired-check@example.com")
        expired_token = create_access_token(
            subject=auth["user"]["id"],
            expires_delta=timedelta(minutes=-5),
        )
        for route in ["/api/auth/me", "/api/dashboard/stats", "/api/billing/overview"]:
            resp = client.get(route, headers={"Authorization": f"Bearer {expired_token}"})
            assert resp.status_code == 401, f"Expired token accepted on {route}"

    def test_4_malformed_tokens_rejected(self, client: TestClient):
        no_sub_token = jwt.encode(
            {"foo": "bar"},
            settings.effective_jwt_secret,
            algorithm=settings.ALGORITHM,
        )
        empty_sub_token = jwt.encode(
            {"sub": ""},
            settings.effective_jwt_secret,
            algorithm=settings.ALGORITHM,
        )
        nonexistent_user_token = create_access_token(subject=str(uuid.uuid4()))

        for bad_token in ["not-a-jwt", "a.b.c", no_sub_token, empty_sub_token, nonexistent_user_token]:
            resp = client.get("/api/auth/me", headers={"Authorization": f"Bearer {bad_token}"})
            assert resp.status_code == 401

    def test_5_valid_token_authenticates_correct_user(self, client: TestClient):
        user_a = _signup_candidate(client, "alice@example.com", full_name="Alice")
        user_b = _signup_candidate(client, "bob@example.com", full_name="Bob")

        me_a = client.get("/api/auth/me", headers={"Authorization": f"Bearer {user_a['access_token']}"})
        me_b = client.get("/api/auth/me", headers={"Authorization": f"Bearer {user_b['access_token']}"})

        assert me_a.status_code == 200
        assert me_a.json()["email"] == "alice@example.com"
        assert me_a.json()["id"] == user_a["user"]["id"]

        assert me_b.status_code == 200
        assert me_b.json()["email"] == "bob@example.com"
        assert me_b.json()["id"] == user_b["user"]["id"]

    def test_6_user_a_cannot_access_user_b_resources_or_spoof_user_id(self, client: TestClient):
        user_a = _signup_candidate(client, "owner-a@example.com", full_name="Owner A")
        user_b = _signup_candidate(client, "attacker-b@example.com", full_name="Attacker B")

        # Seed User A resume, job, and analysis in test DB
        db, gen = _get_test_db()
        try:
            resume_a = Resume(
                id=str(uuid.uuid4()),
                user_id=user_a["user"]["id"],
                title="Alice Secret Resume",
                file_name="alice.txt",
                file_path="/nonexistent/alice.txt",
                file_size=128,
                file_type="text/plain",
                raw_text="Python FastAPI PostgreSQL Alice Resume",
                parsed_sections={"summary": "Backend engineer", "skills": ["Python", "FastAPI"]},
            )
            job_a = JobDescription(
                id=str(uuid.uuid4()),
                user_id=user_a["user"]["id"],
                title="Senior Backend Engineer",
                company="SecretCorp",
                raw_text="Need Python and FastAPI",
                parsed_keywords={"keywords": [{"keyword": "Python", "category": "technical", "importance": "required"}]},
            )
            analysis_a = Analysis(
                id=str(uuid.uuid4()),
                user_id=user_a["user"]["id"],
                resume_id=resume_a.id,
                job_id=job_a.id,
                overall_ats_score=88.0,
                job_match_score=85.0,
                keyword_match_score=82.0,
                quality_score=86.0,
                summary="Alice private analysis",
            )
            report_a = Report(
                id=str(uuid.uuid4()),
                user_id=user_a["user"]["id"],
                analysis_id=analysis_a.id,
                file_path="/nonexistent/alice_report.pdf",
                format="pdf",
            )
            db.add_all([resume_a, job_a, analysis_a, report_a])
            db.commit()
            resume_id = str(resume_a.id)
            job_id = str(job_a.id)
            analysis_id = str(analysis_a.id)
        finally:
            try:
                next(gen)
            except StopIteration:
                pass

        headers_a = {"Authorization": f"Bearer {user_a['access_token']}"}
        headers_b = {"Authorization": f"Bearer {user_b['access_token']}"}

        # B creating a job with spoofed user_id creates it under B's ID, not A's
        created_job = client.post(
            f"/api/jobs?user_id={user_a['user']['id']}",
            json={
                "user_id": user_a["user"]["id"],
                "title": "B Own Job",
                "company": "BCorp",
                "raw_text": "Go microservices",
            },
            headers=headers_b,
        )
        assert created_job.status_code == 200
        b_job_id = created_job.json()["id"]
        assert client.get(f"/api/jobs/{b_job_id}", headers=headers_b).status_code == 200
        assert client.get(f"/api/jobs/{b_job_id}", headers=headers_a).status_code == 403

        # B cannot read, modify, duplicate, or delete A's resources
        assert client.get(f"/api/resumes/{resume_id}", headers=headers_b).status_code == 403
        assert client.put(f"/api/resumes/{resume_id}", json={"title": "Hijacked"}, headers=headers_b).status_code == 403
        assert client.post(f"/api/resumes/{resume_id}/duplicate", headers=headers_b).status_code == 403
        assert client.delete(f"/api/resumes/{resume_id}", headers=headers_b).status_code == 403
        assert client.get(f"/api/jobs/{job_id}", headers=headers_b).status_code == 403
        assert client.delete(f"/api/jobs/{job_id}", headers=headers_b).status_code == 403
        assert client.get(f"/api/analysis/{analysis_id}", headers=headers_b).status_code == 403
        assert client.get(f"/api/reports/{analysis_id}", headers=headers_b).status_code == 403
        assert client.get(f"/api/reports/{analysis_id}/pdf", headers=headers_b).status_code == 403
        assert client.post(
            "/api/analysis",
            json={"resume_id": resume_id, "job_id": job_id},
            headers=headers_b,
        ).status_code == 403
        assert client.post(
            "/api/ai/tailor",
            json={
                "resume_id": resume_id,
                "job_title": "Senior Engineer",
                "company": "TestCo",
                "job_description": "test",
            },
            headers=headers_b,
        ).status_code == 403

        # B's list endpoints do not include A's data
        assert all(r["id"] != resume_id for r in client.get("/api/resumes", headers=headers_b).json())
        assert all(j["id"] != job_id for j in client.get("/api/jobs", headers=headers_b).json())
        assert all(a["id"] != analysis_id for a in client.get("/api/analysis", headers=headers_b).json())


class TestPrivilegeEscalationPrevention:
    def test_7_candidate_signup_creates_free_candidate_account(self, client: TestClient):
        data = _signup_candidate(client, "NewUser@Example.com", full_name="New Candidate")
        user = data["user"]
        assert user["email"] == "newuser@example.com"
        assert user["plan"] == "free"
        assert user["is_recruiter"] is False

    def test_8_signup_cannot_request_pro_enterprise_or_recruiter(self, client: TestClient):
        data = _signup_candidate(
            client,
            "escalate@example.com",
            plan="enterprise",
            is_recruiter=True,
            role="admin",
        )
        user = data["user"]
        assert user["plan"] == "free"
        assert user["is_recruiter"] is False

        me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {data['access_token']}"}).json()
        assert me["plan"] == "free"
        assert me["is_recruiter"] is False

    def test_9_recruiter_login_cannot_promote_candidate_and_signup_blocked(self, client: TestClient):
        cand = _signup_candidate(client, "cand-nopromo@example.com", password="CandidatePassword1!")

        rec_login = client.post(
            "/api/recruiter/auth/login",
            json={"email": "cand-nopromo@example.com", "password": "CandidatePassword1!"},
        )
        assert rec_login.status_code == 403

        # Verify candidate was NOT promoted in the DB
        me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {cand['access_token']}"}).json()
        assert me["is_recruiter"] is False

        # Verify candidate still cannot hit recruiter endpoints
        assert client.get(
            "/api/recruiter/jobs",
            headers={"Authorization": f"Bearer {cand['access_token']}"},
        ).status_code == 403
        assert client.get(
            "/api/copilot/jobs",
            headers={"Authorization": f"Bearer {cand['access_token']}"},
        ).status_code == 403

        # Self-service recruiter signup is disabled
        rec_signup = client.post(
            "/api/recruiter/auth/signup",
            json={"email": "fake-recruiter@example.com", "password": "RecruiterPass123!"},
        )
        assert rec_signup.status_code == 403

    def test_recruiter_account_cross_isolation(self, client: TestClient):
        rec1 = _create_recruiter("rec1@company.com", "RecruiterPass1!")
        rec2 = _create_recruiter("rec2@company.com", "RecruiterPass2!")

        login1 = client.post(
            "/api/recruiter/auth/login",
            json={"email": "rec1@company.com", "password": "RecruiterPass1!"},
        )
        login2 = client.post(
            "/api/recruiter/auth/login",
            json={"email": "rec2@company.com", "password": "RecruiterPass2!"},
        )
        assert login1.status_code == 200
        assert login2.status_code == 200
        token1 = login1.json()["access_token"]
        token2 = login2.json()["access_token"]

        job_resp = client.post(
            "/api/recruiter/jobs",
            json={"title": "Staff SWE", "company": "Acme", "description": "Python Rust"},
            headers={"Authorization": f"Bearer {token1}"},
        )
        assert job_resp.status_code == 200
        job_id = job_resp.json()["id"]

        assert client.get(f"/api/recruiter/jobs/{job_id}", headers={"Authorization": f"Bearer {token2}"}).status_code == 403
        assert client.delete(f"/api/recruiter/jobs/{job_id}", headers={"Authorization": f"Bearer {token2}"}).status_code == 403
        assert client.get(f"/api/recruiter/candidates?job_id={job_id}", headers={"Authorization": f"Bearer {token2}"}).status_code == 403
        assert client.get(f"/api/copilot/analytics?job_id={job_id}", headers={"Authorization": f"Bearer {token2}"}).status_code == 403
        assert all(j["id"] != job_id for j in client.get("/api/recruiter/jobs", headers={"Authorization": f"Bearer {token2}"}).json())


class TestPasswordSecurityAndEnumeration:
    def test_10_plaintext_and_malformed_password_hashes_rejected(self, client: TestClient):
        assert verify_password("PlainText123", "PlainText123") is False
        assert verify_password("hash", "hash") is False
        assert verify_password("", "") is False
        assert verify_password("secret", "$invalid$hash") is False

        db, gen = _get_test_db()
        try:
            u_plain = User(
                id=str(uuid.uuid4()),
                email="legacy-plain@example.com",
                hashed_password="PlainPassword123",
                full_name="Legacy Plain",
                plan="free",
                is_recruiter=False,
            )
            u_bad_hash = User(
                id=str(uuid.uuid4()),
                email="legacy-badhash@example.com",
                hashed_password="hash",
                full_name="Legacy Bad",
                plan="free",
                is_recruiter=False,
            )
            db.add_all([u_plain, u_bad_hash])
            db.commit()
        finally:
            try:
                next(gen)
            except StopIteration:
                pass

        resp_plain = client.post(
            "/api/auth/login",
            json={"email": "legacy-plain@example.com", "password": "PlainPassword123"},
        )
        resp_bad = client.post(
            "/api/auth/login",
            json={"email": "legacy-badhash@example.com", "password": "hash"},
        )
        assert resp_plain.status_code == 401
        assert resp_bad.status_code == 401

    def test_11_correctly_hashed_passwords_authenticate(self, client: TestClient):
        hashed = get_password_hash("CorrectPass99!")
        assert hashed.startswith("$2")
        assert hashed != "CorrectPass99!"
        assert verify_password("CorrectPass99!", hashed) is True

        _signup_candidate(client, "valid-hash@example.com", password="CorrectPass99!")
        login = client.post(
            "/api/auth/login",
            json={"email": "VALID-HASH@example.com", "password": "CorrectPass99!"},
        )
        assert login.status_code == 200
        assert login.json()["user"]["email"] == "valid-hash@example.com"

    def test_12_invalid_credentials_do_not_disclose_account_existence(self, client: TestClient):
        _signup_candidate(client, "exists@example.com", password="RealPassword123!")

        wrong_pw = client.post(
            "/api/auth/login",
            json={"email": "exists@example.com", "password": "WrongPassword123!"},
        )
        missing_acct = client.post(
            "/api/auth/login",
            json={"email": "does-not-exist@example.com", "password": "WrongPassword123!"},
        )
        assert wrong_pw.status_code == 401
        assert missing_acct.status_code == 401
        assert wrong_pw.json() == missing_acct.json()

        rec = _create_recruiter("rec-enum@example.com", "RecruiterSecret1!")
        assert rec.is_recruiter is True
        rec_wrong_pw = client.post(
            "/api/recruiter/auth/login",
            json={"email": "rec-enum@example.com", "password": "WrongPassword123!"},
        )
        rec_missing = client.post(
            "/api/recruiter/auth/login",
            json={"email": "missing-rec@example.com", "password": "WrongPassword123!"},
        )
        assert rec_wrong_pw.status_code == 401
        assert rec_missing.status_code == 401
        assert rec_wrong_pw.json() == rec_missing.json()


class TestProductionAndPublicGuards:
    def test_demo_and_simulation_blocked_in_production(self, client: TestClient, monkeypatch):
        user = _signup_candidate(client, "prod-sim@example.com")
        headers = {"Authorization": f"Bearer {user['access_token']}"}
        monkeypatch.setattr(settings, "ENVIRONMENT", "production")

        assert client.post("/api/auth/demo-login").status_code == 403
        assert client.post("/api/recruiter/auth/demo-login").status_code == 403
        assert client.post("/api/billing/simulate/failed-payment", json={"provider": "stripe"}, headers=headers).status_code == 403
        assert client.post("/api/billing/simulate/trial-expiration", headers=headers).status_code == 403

    def test_public_endpoints_and_demo_sample_isolation(self, client: TestClient):
        assert client.get("/health").status_code == 200
        assert client.get("/api/recruiter/status").status_code == 200

        # Real user analysis must never be returned by /api/analysis/demo/sample
        user = _signup_candidate(client, "sample-check@example.com")
        db, gen = _get_test_db()
        try:
            r = Resume(
                id=str(uuid.uuid4()),
                user_id=user["user"]["id"],
                title="Private",
                file_name="priv.txt",
                file_path="/tmp/priv.txt",
                file_size=10,
                file_type="text/plain",
                raw_text="Private data",
            )
            j = JobDescription(
                id=str(uuid.uuid4()),
                user_id=user["user"]["id"],
                title="Private Job",
                company="PrivCo",
                raw_text="Private job text",
            )
            a = Analysis(
                id=str(uuid.uuid4()),
                user_id=user["user"]["id"],
                resume_id=r.id,
                job_id=j.id,
                overall_ats_score=90.0,
                job_match_score=90.0,
                keyword_match_score=88.0,
                quality_score=89.0,
                summary="Private summary",
            )
            db.add_all([r, j, a])
            db.commit()
        finally:
            try:
                next(gen)
            except StopIteration:
                pass

        # Public sample endpoint must only return the synthetic demo sample, never the real user's analysis
        sample = client.get("/api/analysis/demo/sample")
        assert sample.status_code == 200
        assert sample.json()["id"] == "demo-analysis-alex-stripe"
        assert sample.json()["id"] != str(a.id)
        # Direct ID aliases like "demo" or "sample" on /api/analysis/{id} require authentication
        assert client.get("/api/analysis/demo").status_code == 401
        assert client.get("/api/analysis/sample").status_code == 401
        assert client.get(f"/api/analysis/{a.id}").status_code == 401
