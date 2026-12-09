import io
import math
import time as py_time
from typing import Any, Dict, List, Tuple

from fastapi.testclient import TestClient
from starlette.requests import Request

from app.core.config import ConfigurationError, Settings, settings, validate_settings
from app.core.rate_limit import (
    RedisRateLimitBackend,
    RateLimiterManager,
    rate_limiter,
    resolve_client_ip,
)
from app.core.security import get_password_hash
from app.models.models import User
from main import app
from tests.conftest import TestingSessionLocal


class FakeRedisEvalClient:
    """Deterministic fake Redis client executing sliding-window ZSET semantics via eval."""

    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.sets: Dict[str, List[Tuple[str, float]]] = {}

    def eval(self, script: str, numkeys: int, key: str, now_ms: int, window_ms: int, limit: int, member: str):
        if self.fail:
            raise ConnectionError("redis connection refused")

        window_start = float(now_ms) - float(window_ms)
        entries = [(m, s) for (m, s) in self.sets.get(key, []) if s > window_start]
        self.sets[key] = entries
        count = len(entries)

        if count >= limit:
            oldest = min(s for _, s in entries) if entries else float(now_ms)
            reset_ms = oldest + float(window_ms)
            ttl_ms = max(1000.0, reset_ms - float(now_ms))
            return [0, count, ttl_ms, reset_ms]

        entries.append((member, float(now_ms)))
        oldest = min(s for _, s in entries)
        reset_ms = oldest + float(window_ms)
        return [1, len(entries), float(window_ms), reset_ms]


def _signup(client: TestClient, email: str, password: str = "StrongPassword123!") -> Dict[str, Any]:
    resp = client.post(
        "/api/auth/signup",
        json={"email": email, "password": password, "full_name": "Rate Test User"},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


def _create_recruiter(email: str, password: str = "RecruiterSecret123!") -> User:
    db = TestingSessionLocal()
    try:
        user = User(
            email=email.lower(),
            hashed_password=get_password_hash(password),
            full_name="Recruiter Tester",
            plan="enterprise",
            is_recruiter=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user
    finally:
        db.close()


class TestRateLimitCoreAndAuth:
    def test_auth_login_enforces_limit_and_returns_429_with_retry_after(
        self, client: TestClient, monkeypatch
    ):
        monkeypatch.setattr(settings, "RATE_LIMIT_AUTH_PER_MINUTE", 3)
        monkeypatch.setattr(settings, "RATE_LIMIT_WINDOW_SECONDS", 60)

        for idx in range(3):
            resp = client.post(
                "/api/auth/login",
                json={"email": f"attacker-{idx}@example.com", "password": "WrongPassword1!"},
            )
            assert resp.status_code == 401
            assert resp.headers.get("X-RateLimit-Limit") == "3"
            assert resp.headers.get("X-RateLimit-Remaining") == str(2 - idx)

        blocked = client.post(
            "/api/auth/login",
            json={"email": "attacker-999@example.com", "password": "WrongPassword1!"},
        )
        assert blocked.status_code == 429
        assert int(blocked.headers["Retry-After"]) >= 1
        assert blocked.headers.get("X-RateLimit-Remaining") == "0"
        body = blocked.json()
        assert body["error"] == "rate_limit_exceeded"
        assert "Rate limit exceeded" in body["detail"]
        assert isinstance(body["retry_after"], int) and body["retry_after"] >= 1
        assert "redis" not in blocked.text.lower()
        assert "traceback" not in blocked.text.lower()

    def test_window_expiration_resets_quota_deterministically(self, client: TestClient, monkeypatch):
        now = 1_700_000_000.0
        monkeypatch.setattr("app.core.rate_limit.time.time", lambda: now)
        monkeypatch.setattr(settings, "RATE_LIMIT_AUTH_PER_MINUTE", 2)
        monkeypatch.setattr(settings, "RATE_LIMIT_WINDOW_SECONDS", 60)

        assert client.post("/api/auth/login", json={"email": "a@b.com", "password": "x"}).status_code == 401
        assert client.post("/api/auth/login", json={"email": "a@b.com", "password": "x"}).status_code == 401
        blocked = client.post("/api/auth/login", json={"email": "a@b.com", "password": "x"})
        assert blocked.status_code == 429

        # Advance deterministic clock past 60s window without sleeping
        now += 61.0
        allowed_again = client.post("/api/auth/login", json={"email": "a@b.com", "password": "x"})
        assert allowed_again.status_code == 401

    def test_auth_signup_and_recruiter_login_share_strict_auth_protection(
        self, client: TestClient, monkeypatch
    ):
        monkeypatch.setattr(settings, "RATE_LIMIT_AUTH_PER_MINUTE", 3)
        _create_recruiter("rec-rl@example.com", "RecruiterSecret123!")

        r1 = client.post(
            "/api/auth/signup",
            json={"email": "s1@example.com", "password": "Password123!"},
        )
        r2 = client.post(
            "/api/recruiter/auth/login",
            json={"email": "rec-rl@example.com", "password": "WrongPassword1!"},
        )
        r3 = client.post(
            "/api/recruiter/auth/login",
            json={"email": "rec-rl@example.com", "password": "RecruiterSecret123!"},
        )
        assert r1.status_code == 200
        assert r2.status_code == 401
        assert r3.status_code == 200

        r4 = client.post(
            "/api/auth/signup",
            json={"email": "s2@example.com", "password": "Password123!"},
        )
        assert r4.status_code == 429


class TestUserAndEndpointIsolation:
    def test_authenticated_user_limits_and_independent_user_buckets(
        self, client: TestClient, monkeypatch
    ):
        monkeypatch.setattr(settings, "RATE_LIMIT_AI_PER_MINUTE", 2)
        monkeypatch.setattr(settings, "RATE_LIMIT_AUTH_PER_MINUTE", 20)

        user_a = _signup(client, "usera-rl@example.com")
        user_b = _signup(client, "userb-rl@example.com")
        headers_a = {"Authorization": f"Bearer {user_a['access_token']}"}
        headers_b = {"Authorization": f"Bearer {user_b['access_token']}"}

        payload = {"bullet": "Built REST APIs using FastAPI.", "style": "achievement"}
        assert client.post("/api/ai/improve-bullet", json=payload, headers=headers_a).status_code == 200
        assert client.post("/api/ai/improve-bullet", json=payload, headers=headers_a).status_code == 200

        # User A hits per-user AI limit even if attempting to spoof forwarded IP headers
        spoof_headers_a = {**headers_a, "X-Forwarded-For": "203.0.113.250"}
        assert client.post("/api/ai/improve-bullet", json=payload, headers=spoof_headers_a).status_code == 429

        # Independent User B on the same IP still has their own user bucket within IP ceiling (2 * 3 = 6)
        assert client.post("/api/ai/improve-bullet", json=payload, headers=headers_b).status_code == 200

        # Unauthenticated flooding cannot avoid throttling and falls back cleanly on IP limit
        assert client.post("/api/ai/improve-bullet", json=payload).status_code == 401
        assert client.post("/api/ai/improve-bullet", json=payload).status_code == 401
        assert client.post("/api/ai/improve-bullet", json=payload).status_code == 429

    def test_upload_export_recruiter_and_copilot_rate_limits_while_reads_stay_open(
        self, client: TestClient, monkeypatch
    ):
        monkeypatch.setattr(settings, "RATE_LIMIT_UPLOAD_PER_MINUTE", 2)
        monkeypatch.setattr(settings, "RATE_LIMIT_EXPORT_PER_MINUTE", 2)
        monkeypatch.setattr(settings, "RATE_LIMIT_RECRUITER_BATCH_PER_MINUTE", 2)
        monkeypatch.setattr(settings, "RATE_LIMIT_AUTH_PER_MINUTE", 20)

        cand = _signup(client, "upload-cand@example.com")
        cand_headers = {"Authorization": f"Bearer {cand['access_token']}"}

        # 2 valid uploads succeed; 3rd returns 429
        for idx in range(2):
            up = client.post(
                "/api/resumes/upload",
                files={"file": (f"resume_{idx}.txt", b"Senior Python FastAPI Engineer", "text/plain")},
                headers=cand_headers,
            )
            assert up.status_code == 200
        up_blocked = client.post(
            "/api/resumes/upload",
            files={"file": ("resume_3.txt", b"Senior Python FastAPI Engineer", "text/plain")},
            headers=cand_headers,
        )
        assert up_blocked.status_code == 429

        # Read-only endpoints remain accessible even while upload limit is exhausted
        for _ in range(5):
            assert client.get("/health").status_code == 200
            assert client.get("/api/dashboard/stats", headers=cand_headers).status_code == 200
            assert client.get("/api/resumes", headers=cand_headers).status_code == 200
            assert client.get("/api/auth/me", headers=cand_headers).status_code == 200

        # Recruiter export & copilot batch limits
        _create_recruiter("batch-rec@example.com", "RecruiterSecret123!")
        rec_token = client.post(
            "/api/recruiter/auth/login",
            json={"email": "batch-rec@example.com", "password": "RecruiterSecret123!"},
        ).json()["access_token"]
        rec_headers = {"Authorization": f"Bearer {rec_token}"}

        assert client.get("/api/recruiter/export/csv", headers=rec_headers).status_code == 200
        assert client.get("/api/recruiter/export/pdf", headers=rec_headers).status_code == 200
        assert client.get("/api/recruiter/export/csv", headers=rec_headers).status_code == 429

        assert client.post("/api/copilot/batch-evaluate", json={}, headers=rec_headers).status_code == 200
        assert client.post("/api/copilot/batch-evaluate", json={}, headers=rec_headers).status_code == 200
        assert client.post("/api/copilot/batch-evaluate", json={}, headers=rec_headers).status_code == 429


class TestProxyAndIpSpoofingProtection:
    def test_untrusted_forwarded_headers_ignored_against_spoofing(self, db_session, monkeypatch):
        from app.api.deps import get_db as deps_get_db
        from app.core.database import get_db as core_get_db

        def override_db():
            yield db_session

        app.dependency_overrides[deps_get_db] = override_db
        app.dependency_overrides[core_get_db] = override_db
        try:
            monkeypatch.setattr(settings, "TRUSTED_PROXY_IPS", "")
            monkeypatch.setattr(settings, "RATE_LIMIT_AUTH_PER_MINUTE", 2)

            with TestClient(app, client=("198.51.100.10", 5000)) as direct_client:
                assert (
                    direct_client.post(
                        "/api/auth/login",
                        json={"email": "x@example.com", "password": "wrong"},
                        headers={"X-Forwarded-For": "1.1.1.1"},
                    ).status_code
                    == 401
                )
                assert (
                    direct_client.post(
                        "/api/auth/login",
                        json={"email": "x@example.com", "password": "wrong"},
                        headers={"X-Forwarded-For": "2.2.2.2"},
                    ).status_code
                    == 401
                )
                # Rotating X-Forwarded-For still hits the real peer IP limit
                assert (
                    direct_client.post(
                        "/api/auth/login",
                        json={"email": "x@example.com", "password": "wrong"},
                        headers={"X-Forwarded-For": "3.3.3.3", "X-Real-IP": "4.4.4.4"},
                    ).status_code
                    == 429
                )
        finally:
            app.dependency_overrides.clear()

    def test_trusted_proxy_right_to_left_resolution_and_left_spoof_resistance(
        self, db_session, monkeypatch
    ):
        # Unit verification of right-to-left proxy stripping
        req = Request(
            {
                "type": "http",
                "client": ("10.0.0.5", 443),
                "headers": [
                    (b"x-forwarded-for", b"9.9.9.9, 203.0.113.42, 10.0.1.9"),
                ],
            }
        )
        assert resolve_client_ip(req, "10.0.0.0/8") == "203.0.113.42"

        # End-to-end TestClient behind trusted proxy 10.0.0.5
        from app.api.deps import get_db as deps_get_db
        from app.core.database import get_db as core_get_db

        def override_db():
            yield db_session

        app.dependency_overrides[deps_get_db] = override_db
        app.dependency_overrides[core_get_db] = override_db
        try:
            monkeypatch.setattr(settings, "TRUSTED_PROXY_IPS", "10.0.0.0/8")
            monkeypatch.setattr(settings, "RATE_LIMIT_AUTH_PER_MINUTE", 2)

            with TestClient(app, client=("10.0.0.5", 5000)) as proxy_client:
                # Client A spoofs left-most header 1.1.1.1 / 2.2.2.2 while real hop before proxy is 203.0.113.1
                assert (
                    proxy_client.post(
                        "/api/auth/login",
                        json={"email": "x@example.com", "password": "wrong"},
                        headers={"X-Forwarded-For": "1.1.1.1, 203.0.113.1, 10.0.0.8"},
                    ).status_code
                    == 401
                )
                assert (
                    proxy_client.post(
                        "/api/auth/login",
                        json={"email": "x@example.com", "password": "wrong"},
                        headers={"X-Forwarded-For": "2.2.2.2, 203.0.113.1"},
                    ).status_code
                    == 401
                )
                assert (
                    proxy_client.post(
                        "/api/auth/login",
                        json={"email": "x@example.com", "password": "wrong"},
                        headers={"X-Forwarded-For": "8.8.8.8, 203.0.113.1"},
                    ).status_code
                    == 429
                )

                # Separate external Client B through the same trusted proxy is NOT blocked
                client_b_resp = proxy_client.post(
                    "/api/auth/login",
                    json={"email": "x@example.com", "password": "wrong"},
                    headers={"X-Forwarded-For": "198.51.100.77, 10.0.0.9"},
                )
                assert client_b_resp.status_code == 401
        finally:
            app.dependency_overrides.clear()


class TestRedisAndProductionSafety:
    def test_production_requires_redis_url_at_startup_and_fails_closed_at_runtime(
        self, client: TestClient, monkeypatch
    ):
        # 1. Startup config validation requires REDIS_URL in production unless explicitly opted out
        bad_cfg = Settings(
            GEMINI_API_KEY="test-key",
            DATABASE_URL="postgresql://u:p@localhost:5432/db",
            SECRET_KEY="a-very-strong-unique-production-secret-key-2026",
            ENVIRONMENT="production",
            REDIS_URL=None,
        )
        try:
            validate_settings(bad_cfg)
            assert False, "Expected ConfigurationError when REDIS_URL is missing in production"
        except ConfigurationError as exc:
            assert "REDIS_URL" in str(exc)

        # 2. Runtime production request fails closed (503) if REDIS_URL is missing
        monkeypatch.setattr(settings, "ENVIRONMENT", "production")
        monkeypatch.setattr(settings, "REDIS_URL", None)
        monkeypatch.setattr(settings, "RATE_LIMIT_ALLOW_IN_MEMORY_IN_PRODUCTION", False)
        monkeypatch.setattr(settings, "RATE_LIMIT_FAIL_CLOSED", True)

        resp = client.post("/api/auth/login", json={"email": "u@example.com", "password": "pw"})
        assert resp.status_code == 503
        assert int(resp.headers.get("Retry-After", "0")) >= 1
        assert "redis" not in resp.text.lower()

        # Demo-login still returns 403 in production before limiter storage
        assert client.post("/api/auth/demo-login").status_code == 403
        assert client.post("/api/recruiter/auth/demo-login").status_code == 403

    def test_redis_backend_shared_across_workers_and_fails_closed_on_outage(
        self, client: TestClient, monkeypatch
    ):
        fake_redis = FakeRedisEvalClient()
        worker1_backend = RedisRateLimitBackend("redis://fake:6379/0", client=fake_redis)
        worker2_backend = RedisRateLimitBackend("redis://fake:6379/0", client=fake_redis)

        mgr1 = RateLimiterManager()
        mgr2 = RateLimiterManager()
        mgr1.set_redis_backend_for_tests(worker1_backend)
        mgr2.set_redis_backend_for_tests(worker2_backend)

        monkeypatch.setattr(settings, "ENVIRONMENT", "production")
        monkeypatch.setattr(settings, "REDIS_URL", "redis://fake:6379/0")
        monkeypatch.setattr(settings, "RATE_LIMIT_FAIL_CLOSED", True)

        # Simulate requests hitting 2 separate worker processes sharing Redis
        r1 = mgr1.get_backend().check_and_increment("auth:ip:203.0.113.5", limit=2, window_seconds=60)
        r2 = mgr2.get_backend().check_and_increment("auth:ip:203.0.113.5", limit=2, window_seconds=60)
        r3 = mgr1.get_backend().check_and_increment("auth:ip:203.0.113.5", limit=2, window_seconds=60)
        assert r1.allowed is True and r1.remaining == 1
        assert r2.allowed is True and r2.remaining == 0
        assert r3.allowed is False and r3.retry_after >= 1

        # Integration through FastAPI TestClient using fake Redis backend
        rate_limiter.set_redis_backend_for_tests(worker1_backend)
        monkeypatch.setattr(settings, "RATE_LIMIT_AUTH_PER_MINUTE", 2)

        assert client.post("/api/auth/login", json={"email": "x@y.com", "password": "bad"}).status_code == 401
        assert client.post("/api/auth/login", json={"email": "x@y.com", "password": "bad"}).status_code == 401
        assert client.post("/api/auth/login", json={"email": "x@y.com", "password": "bad"}).status_code == 429

        # Simulate Redis outage -> fails closed with 503 rather than silently bypassing limits
        fake_redis.fail = True
        outage = client.post("/api/auth/login", json={"email": "x@y.com", "password": "bad"})
        assert outage.status_code == 503
        assert outage.headers.get("Retry-After") == "30"
        assert "connection refused" not in outage.text.lower()
