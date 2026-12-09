"""
ResumeIQ AI — Production-Conscious Rate Limiting & Abuse Protection
===================================================================
Provides:
- Trusted-proxy-aware client IP resolution (right-to-left X-Forwarded-For validation).
- Shared Redis sliding-window counter backend for multi-worker production deployments.
- Explicit development-only process-local in-memory sliding-window backend.
- Fail-closed behavior when production Redis storage is missing or unavailable.
- FastAPI route dependencies returning structured HTTP 429 / 503 with Retry-After headers.
"""

from __future__ import annotations

import ipaddress
import logging
import math
import threading
import time
import uuid
from collections import defaultdict, deque
from dataclasses import dataclass
from typing import Deque, Dict, Optional, Protocol, Tuple, Union

from fastapi import Depends, HTTPException, Request, Response, status

from app.core.config import settings
from app.core.security import decode_access_token

logger = logging.getLogger("resumeiq.rate_limit")

IpNetwork = Union[ipaddress.IPv4Network, ipaddress.IPv6Network]


class RateLimitExceededError(HTTPException):
    """Structured HTTP 429 error carrying Retry-After and rate-limit headers."""

    def __init__(self, result: "RateLimitResult") -> None:
        self.retry_after = result.retry_after
        self.limit = result.limit
        self.reset_at = result.reset_at
        super().__init__(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Too many requests; please retry shortly.",
            headers={
                "Retry-After": str(result.retry_after),
                "X-RateLimit-Limit": str(result.limit),
                "X-RateLimit-Remaining": "0",
                "X-RateLimit-Reset": str(result.reset_at),
            },
        )

# Atomic Redis sliding-window rate limiter script.
# KEYS[1] = rate limit key
# ARGV[1] = current timestamp in ms
# ARGV[2] = window size in ms
# ARGV[3] = max allowed requests
# ARGV[4] = unique request token
_REDIS_SLIDING_WINDOW_LUA = """
local key = KEYS[1]
local now_ms = tonumber(ARGV[1])
local window_ms = tonumber(ARGV[2])
local limit = tonumber(ARGV[3])
local member = ARGV[4]
local window_start = now_ms - window_ms

redis.call('ZREMRANGEBYSCORE', key, '-inf', window_start)
local count = redis.call('ZCARD', key)

if count >= limit then
    local oldest = redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')
    local reset_ms = now_ms + window_ms
    if oldest and #oldest >= 2 then
        reset_ms = tonumber(oldest[2]) + window_ms
    end
    local ttl_ms = math.max(1000, reset_ms - now_ms)
    return {0, count, ttl_ms, reset_ms}
end

redis.call('ZADD', key, now_ms, member)
redis.call('PEXPIRE', key, window_ms)

local oldest = redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')
local reset_ms = now_ms + window_ms
if oldest and #oldest >= 2 then
    reset_ms = tonumber(oldest[2]) + window_ms
end
return {1, count + 1, window_ms, reset_ms}
"""


@dataclass(frozen=True)
class RateLimitResult:
    allowed: bool
    limit: int
    remaining: int
    retry_after: int
    reset_at: int


class RateLimitStorageError(RuntimeError):
    """Raised when the configured distributed rate-limit storage is unavailable."""


class RateLimitBackend(Protocol):
    def check_and_increment(self, key: str, limit: int, window_seconds: int) -> RateLimitResult:
        ...

    def reset(self) -> None:
        ...


class InMemoryRateLimitBackend:
    """
    Development/test-only process-local sliding-window rate limiter.

    LIMITATION: Counters exist only in the current Python process's RAM and are NOT
    shared across multiple Uvicorn/Gunicorn workers or horizontally scaled instances.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: Dict[str, Deque[float]] = defaultdict(deque)

    def check_and_increment(self, key: str, limit: int, window_seconds: int) -> RateLimitResult:
        now = time.time()
        window_start = now - float(window_seconds)
        with self._lock:
            bucket = self._buckets[key]
            while bucket and bucket[0] <= window_start:
                bucket.popleft()

            count = len(bucket)
            if count >= limit:
                oldest = bucket[0] if bucket else now
                reset_at = math.ceil(oldest + window_seconds)
                retry_after = max(1, math.ceil((oldest + window_seconds) - now))
                return RateLimitResult(
                    allowed=False,
                    limit=limit,
                    remaining=0,
                    retry_after=retry_after,
                    reset_at=reset_at,
                )

            bucket.append(now)
            oldest = bucket[0]
            reset_at = math.ceil(oldest + window_seconds)
            remaining = max(0, limit - len(bucket))
            return RateLimitResult(
                allowed=True,
                limit=limit,
                remaining=remaining,
                retry_after=0,
                reset_at=reset_at,
            )

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


class RedisRateLimitBackend:
    """
    Distributed Redis-backed sliding-window rate limiter safe across multiple workers.
    """

    def __init__(self, redis_url: str, key_prefix: str = "resumeiq:rl:", client: Optional[object] = None) -> None:
        self.redis_url = redis_url
        self.key_prefix = key_prefix
        if client is not None:
            self._client = client
        else:
            try:
                import redis  # type: ignore import-not-found
            except ImportError as exc:
                raise RateLimitStorageError("Redis client library is not installed.") from exc

            self._client = redis.Redis.from_url(
                redis_url,
                decode_responses=False,
                socket_connect_timeout=1.5,
                socket_timeout=1.5,
            )

    def check_and_increment(self, key: str, limit: int, window_seconds: int) -> RateLimitResult:
        now_ms = int(time.time() * 1000)
        window_ms = max(1000, window_seconds * 1000)
        full_key = f"{self.key_prefix}{key}"
        member = f"{now_ms}:{uuid.uuid4().hex}"

        try:
            raw = self._client.eval(  # type: ignore[attr-defined]
                _REDIS_SLIDING_WINDOW_LUA,
                1,
                full_key,
                now_ms,
                window_ms,
                limit,
                member,
            )
            allowed_flag = int(raw[0])
            count = int(raw[1])
            ttl_ms = int(raw[2])
            reset_ms = int(raw[3])
        except Exception as exc:
            raise RateLimitStorageError("Redis rate-limit operation failed.") from exc

        reset_at = math.ceil(reset_ms / 1000.0)
        if allowed_flag == 0:
            retry_after = max(1, math.ceil(ttl_ms / 1000.0))
            return RateLimitResult(
                allowed=False,
                limit=limit,
                remaining=0,
                retry_after=retry_after,
                reset_at=reset_at,
            )

        remaining = max(0, limit - count)
        return RateLimitResult(
            allowed=True,
            limit=limit,
            remaining=remaining,
            retry_after=0,
            reset_at=reset_at,
        )

    def reset(self) -> None:
        # Never flush an entire shared Redis DB; no-op outside dedicated test fakes.
        return None


def parse_trusted_proxy_networks(raw: str) -> Tuple[IpNetwork, ...]:
    """Parse comma-separated IPs or CIDRs into immutable ip_network objects."""
    networks = []
    for item in (raw or "").split(","):
        candidate = item.strip()
        if not candidate:
            continue
        try:
            networks.append(ipaddress.ip_network(candidate, strict=False))
        except ValueError:
            logger.warning("Ignoring malformed TRUSTED_PROXY_IPS entry: %s", candidate)
    return tuple(networks)


def _is_ip_in_networks(ip_str: str, networks: Tuple[IpNetwork, ...]) -> bool:
    if not networks:
        return False
    try:
        parsed = ipaddress.ip_address(ip_str)
    except ValueError:
        return False
    return any(parsed in net for net in networks)


def _parse_valid_ip(raw_ip: str) -> Optional[str]:
    candidate = (raw_ip or "").strip()
    if not candidate:
        return None
    try:
        return str(ipaddress.ip_address(candidate))
    except ValueError:
        return None


def resolve_client_ip(request: Request, trusted_proxies_raw: Optional[str] = None) -> str:
    """
    Resolve client IP safely.

    Forwarded headers (X-Forwarded-For, X-Real-IP) are ignored unless the immediate TCP
    peer (request.client.host) belongs to TRUSTED_PROXY_IPS. When trusted, X-Forwarded-For
    is inspected right-to-left, stripping trusted proxy hops so spoofed left-side values
    cannot bypass rate limits.
    """
    peer_host = request.client.host if request.client and request.client.host else ""
    normalized_peer = _parse_valid_ip(peer_host) or (peer_host or "unknown")

    proxy_spec = settings.TRUSTED_PROXY_IPS if trusted_proxies_raw is None else trusted_proxies_raw
    trusted_networks = parse_trusted_proxy_networks(proxy_spec)

    if not trusted_networks or not _is_ip_in_networks(normalized_peer, trusted_networks):
        return normalized_peer

    xff_header = request.headers.get("x-forwarded-for", "")
    if xff_header:
        hops = [part.strip() for part in xff_header.split(",") if part.strip()]
        for hop in reversed(hops):
            valid_hop = _parse_valid_ip(hop)
            if not valid_hop:
                continue
            if _is_ip_in_networks(valid_hop, trusted_networks):
                continue
            return valid_hop

    x_real_ip = _parse_valid_ip(request.headers.get("x-real-ip", ""))
    if x_real_ip and not _is_ip_in_networks(x_real_ip, trusted_networks):
        return x_real_ip

    return normalized_peer


def _extract_verified_user_id(request: Request) -> Optional[str]:
    auth_header = request.headers.get("authorization", "")
    if not auth_header.lower().startswith("bearer "):
        return None
    token = auth_header[7:].strip()
    if not token:
        return None
    return decode_access_token(token)


class RateLimiterManager:
    """Manages active rate-limit storage backend and warns cleanly on local fallback."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._memory_backend = InMemoryRateLimitBackend()
        self._redis_backend: Optional[RedisRateLimitBackend] = None
        self._redis_url_cached: Optional[str] = None
        self._warned_local_memory = False

    def reset_in_memory(self) -> None:
        self._memory_backend.reset()

    def set_redis_backend_for_tests(self, backend: Optional[RedisRateLimitBackend]) -> None:
        with self._lock:
            self._redis_backend = backend
            self._redis_url_cached = backend.redis_url if backend else None

    def get_backend(self) -> RateLimitBackend:
        storage_pref = (settings.RATE_LIMIT_STORAGE_BACKEND or "auto").strip().lower()
        redis_url = (settings.REDIS_URL or "").strip()

        if settings.is_production:
            if storage_pref == "memory":
                if settings.RATE_LIMIT_ALLOW_IN_MEMORY_IN_PRODUCTION:
                    return self._use_memory_with_warning(in_production=True)
                raise RateLimitStorageError(
                    "In-memory rate limiting is disallowed in production without explicit override."
                )

            if not redis_url:
                if settings.RATE_LIMIT_ALLOW_IN_MEMORY_IN_PRODUCTION:
                    return self._use_memory_with_warning(in_production=True)
                raise RateLimitStorageError(
                    "REDIS_URL must be configured for production rate limiting."
                )

            return self._get_or_create_redis(redis_url)

        # Development / test environments
        if storage_pref == "redis" or (storage_pref == "auto" and redis_url):
            if not redis_url:
                raise RateLimitStorageError("RATE_LIMIT_STORAGE_BACKEND=redis requires REDIS_URL.")
            try:
                return self._get_or_create_redis(redis_url)
            except RateLimitStorageError:
                if storage_pref == "redis":
                    raise
                return self._use_memory_with_warning(in_production=False)

        return self._use_memory_with_warning(in_production=False)

    def _get_or_create_redis(self, redis_url: str) -> RedisRateLimitBackend:
        with self._lock:
            if self._redis_backend is None or self._redis_url_cached != redis_url:
                self._redis_backend = RedisRateLimitBackend(redis_url=redis_url)
                self._redis_url_cached = redis_url
            return self._redis_backend

    def _use_memory_with_warning(self, in_production: bool) -> InMemoryRateLimitBackend:
        if not self._warned_local_memory:
            self._warned_local_memory = True
            if in_production:
                logger.warning(
                    "Rate limiter running in explicit single-process memory mode in production; "
                    "limits are NOT shared across multiple workers."
                )
            else:
                logger.info(
                    "Rate limiter using development-only process-local memory backend (no REDIS_URL)."
                )
        return self._memory_backend


rate_limiter = RateLimiterManager()


def _apply_rate_limit_headers(request: Request, response: Response, result: RateLimitResult) -> None:
    headers = {
        "X-RateLimit-Limit": str(result.limit),
        "X-RateLimit-Remaining": str(result.remaining),
        "X-RateLimit-Reset": str(result.reset_at),
    }
    request.state.rate_limit_headers = headers
    for header_name, header_val in headers.items():
        response.headers[header_name] = header_val


def _raise_429(result: RateLimitResult) -> None:
    raise RateLimitExceededError(result)


def enforce_rate_limit(
    *,
    scope: str,
    limit: int,
    window_seconds: int,
    per_user: bool = False,
    ip_multiplier: int = 3,
    request: Request,
    response: Response,
) -> None:
    if not settings.RATE_LIMIT_ENABLED:
        return

    client_ip = resolve_client_ip(request)
    user_id = _extract_verified_user_id(request) if per_user else None

    try:
        backend = rate_limiter.get_backend()

        if per_user and user_id:
            # 1) User-level quota prevents bypassing limits by rotating IPs or spoofed headers.
            user_res = backend.check_and_increment(f"{scope}:user:{user_id}", limit, window_seconds)
            if not user_res.allowed:
                _raise_429(user_res)

            # 2) Shared IP ceiling prevents abuse via mass-creating accounts from one IP.
            ip_limit = max(limit, limit * max(1, ip_multiplier))
            ip_res = backend.check_and_increment(f"{scope}:ip:{client_ip}", ip_limit, window_seconds)
            if not ip_res.allowed:
                _raise_429(ip_res)

            _apply_rate_limit_headers(request, response, user_res)
            return

        bucket_kind = "anon" if per_user else "ip"
        ip_res = backend.check_and_increment(f"{scope}:{bucket_kind}:{client_ip}", limit, window_seconds)
        if not ip_res.allowed:
            _raise_429(ip_res)

        _apply_rate_limit_headers(request, response, ip_res)
    except HTTPException:
        raise
    except RateLimitStorageError:
        logger.error("Rate limit storage failure on scope=%s", scope)
        if settings.RATE_LIMIT_FAIL_CLOSED:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Rate limiting service temporarily unavailable. Please retry shortly.",
                headers={"Retry-After": "30"},
            )


def rate_limit_dependency(
    scope: str,
    limit_attr: str,
    *,
    per_user: bool = True,
    ip_multiplier: int = 3,
):
    """
    Build a FastAPI dependency resolving dynamic settings values at request time.
    """

    def _dependency(request: Request, response: Response) -> None:
        limit = max(1, int(getattr(settings, limit_attr, settings.RATE_LIMIT_PER_MINUTE)))
        window_seconds = max(1, settings.RATE_LIMIT_WINDOW_SECONDS)
        enforce_rate_limit(
            scope=scope,
            limit=limit,
            window_seconds=window_seconds,
            per_user=per_user,
            ip_multiplier=ip_multiplier,
            request=request,
            response=response,
        )

    return Depends(_dependency)


def block_in_production_dependency(detail: str):
    """Ensure dev/demo endpoints fail with 403 in production before touching limiter storage."""

    def _guard() -> None:
        if settings.is_production:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=detail,
            )

    return Depends(_guard)


rate_limit_auth = rate_limit_dependency("auth", "RATE_LIMIT_AUTH_PER_MINUTE", per_user=False)
rate_limit_upload = rate_limit_dependency("upload", "RATE_LIMIT_UPLOAD_PER_MINUTE", per_user=True)
rate_limit_ai = rate_limit_dependency("ai", "RATE_LIMIT_AI_PER_MINUTE", per_user=True)
rate_limit_recruiter_batch = rate_limit_dependency(
    "recruiter_batch", "RATE_LIMIT_RECRUITER_BATCH_PER_MINUTE", per_user=True
)
rate_limit_export = rate_limit_dependency("export", "RATE_LIMIT_EXPORT_PER_MINUTE", per_user=True)
rate_limit_webhook = rate_limit_dependency("webhook", "RATE_LIMIT_WEBHOOK_PER_MINUTE", per_user=False)
rate_limit_billing = rate_limit_dependency("billing", "RATE_LIMIT_WEBHOOK_PER_MINUTE", per_user=True)
rate_limit_mutation = rate_limit_dependency("mutation", "RATE_LIMIT_PER_MINUTE", per_user=True)
