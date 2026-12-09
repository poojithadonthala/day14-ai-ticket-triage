"""Small in-memory login rate limiter for the lab API.

This is intentionally dependency-free and process-local. For a multi-worker or
multi-instance deployment, use a shared store such as Redis or a gateway-level
rate limiter.
"""

import os
import time
from collections import defaultdict, deque
from threading import Lock

from fastapi import HTTPException, Request, status


def _env_int(name: str, default: int) -> int:
    try:
        value = int(os.getenv(name, str(default)))
    except ValueError:
        return default
    return value if value > 0 else default


class LoginRateLimiter:
    def __init__(
        self,
        max_email_failures: int | None = None,
        max_ip_failures: int | None = None,
        window_seconds: int | None = None,
    ) -> None:
        self.max_email_failures = max_email_failures or _env_int(
            "LOGIN_RATE_LIMIT_MAX_EMAIL_FAILURES", 5
        )
        self.max_ip_failures = max_ip_failures or _env_int(
            "LOGIN_RATE_LIMIT_MAX_IP_FAILURES", 30
        )
        self.window_seconds = window_seconds or _env_int(
            "LOGIN_RATE_LIMIT_WINDOW_SECONDS", 300
        )
        self._email_failures: dict[str, deque[float]] = defaultdict(deque)
        self._ip_failures: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    @staticmethod
    def _normalize_email(email: str) -> str:
        return email.strip().lower()

    @staticmethod
    def _client_ip(request: Request) -> str:
        return request.client.host if request.client is not None else "unknown"

    @staticmethod
    def _prune(bucket: deque[float], cutoff: float) -> None:
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()

    def _retry_after(self, bucket: deque[float], now: float) -> int:
        if not bucket:
            return self.window_seconds
        remaining = self.window_seconds - (now - bucket[0])
        return max(1, int(remaining) + 1)

    def check(self, request: Request, email: str) -> None:
        """Raise 429 if either the email or client IP is currently limited."""
        now = time.monotonic()
        cutoff = now - self.window_seconds
        email_key = self._normalize_email(email)
        ip_key = self._client_ip(request)

        with self._lock:
            email_bucket = self._email_failures[email_key]
            ip_bucket = self._ip_failures[ip_key]
            self._prune(email_bucket, cutoff)
            self._prune(ip_bucket, cutoff)

            if (
                len(email_bucket) >= self.max_email_failures
                or len(ip_bucket) >= self.max_ip_failures
            ):
                retry_after = max(
                    self._retry_after(email_bucket, now)
                    if len(email_bucket) >= self.max_email_failures
                    else 0,
                    self._retry_after(ip_bucket, now)
                    if len(ip_bucket) >= self.max_ip_failures
                    else 0,
                )
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many login attempts. Try again later.",
                    headers={"Retry-After": str(retry_after)},
                )

    def record_failure(self, request: Request, email: str) -> None:
        now = time.monotonic()
        email_key = self._normalize_email(email)
        ip_key = self._client_ip(request)

        with self._lock:
            self._email_failures[email_key].append(now)
            self._ip_failures[ip_key].append(now)

    def reset_email(self, email: str) -> None:
        with self._lock:
            self._email_failures.pop(self._normalize_email(email), None)

    def reset(self) -> None:
        with self._lock:
            self._email_failures.clear()
            self._ip_failures.clear()


login_rate_limiter = LoginRateLimiter()
