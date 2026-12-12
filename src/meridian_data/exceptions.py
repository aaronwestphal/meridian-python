"""Typed exception hierarchy for the Meridian Data Python SDK."""

from __future__ import annotations

from typing import Any


class MeridianError(Exception):
    """Base exception for all Meridian SDK errors."""


class MeridianAPIError(MeridianError):
    """Raised when the Meridian API returns an unexpected HTTP error status."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        response_body: Any = None,
        url: str | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.response_body = response_body
        self.url = url


class MeridianAuthError(MeridianAPIError):
    """Raised on HTTP 401/403 authentication or authorization failures."""


class MeridianRateLimitError(MeridianAPIError):
    """Raised on HTTP 429 rate-limit responses after retries are exhausted."""

    def __init__(
        self,
        message: str,
        *,
        retry_after: float | None = None,
        status_code: int = 429,
        response_body: Any = None,
        url: str | None = None,
    ) -> None:
        super().__init__(message, status_code=status_code, response_body=response_body, url=url)
        self.retry_after = retry_after


class MeridianPaymentRequiredError(MeridianAPIError):
    """Raised on HTTP 402 when an x402 micropayment header is required."""

    def __init__(
        self,
        message: str,
        *,
        x402_requirements: dict[str, Any] | None = None,
        status_code: int = 402,
        response_body: Any = None,
        url: str | None = None,
    ) -> None:
        super().__init__(message, status_code=status_code, response_body=response_body, url=url)
        self.x402_requirements = x402_requirements or {}
