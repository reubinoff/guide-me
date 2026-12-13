"""
Rate Limiting Middleware for refresh token endpoint protection.

Implements a sliding window rate limiter to prevent brute force attacks
on the /auth/refresh endpoint. Uses in-memory storage which is acceptable
for single-instance deployments. For distributed deployments, consider
using Redis-based rate limiting.

Configuration:
- refresh_endpoint_limit: Max requests per window (default: 10)
- refresh_endpoint_window: Window size in seconds (default: 60)
- enabled: Enable/disable rate limiting (default: True)
- trusted_proxies: List of IPs/CIDRs allowed to set X-Forwarded-For (default: localhost only)
"""

import ipaddress
from collections import defaultdict, deque
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from functools import wraps
from typing import cast

import logfire
from fastapi import HTTPException, Request, status

from service.config import RateLimitConfig


class RateLimiter:
    """
    In-memory sliding window rate limiter.

    Uses a deque per IP to store request timestamps.
    Old timestamps are cleaned up on each request.
    """

    def __init__(self, config: RateLimitConfig):
        self.config = config
        # Dict of IP -> deque of request timestamps
        self._requests: dict[str, deque[float]] = defaultdict(deque)
        self._last_cleanup = datetime.now(UTC).timestamp()
        # Parse trusted proxies into network objects for efficient matching
        self._trusted_networks: list[ipaddress.IPv4Network | ipaddress.IPv6Network] = []
        for proxy in config.trusted_proxies:
            try:
                # Try parsing as a network (CIDR notation)
                network = ipaddress.ip_network(proxy, strict=False)
                self._trusted_networks.append(network)
            except ValueError:
                logfire.warn("Invalid trusted proxy address, skipping", extra={"proxy": proxy})

    def _is_trusted_proxy(self, ip: str) -> bool:
        """Check if the given IP is in the trusted proxies list."""
        try:
            addr = ipaddress.ip_address(ip)
            return any(addr in network for network in self._trusted_networks)
        except ValueError:
            return False

    def _cleanup_stale_ips(self, now: float) -> None:
        """Remove IPs that haven't made requests recently."""
        # Cleanup every 60 seconds (or window size)
        if now - self._last_cleanup < self.config.refresh_endpoint_window:
            return

        self._last_cleanup = now
        window_start = now - self.config.refresh_endpoint_window

        # Create list of keys to avoid runtime error during iteration
        for ip in list(self._requests.keys()):
            requests = self._requests[ip]
            # Remove old timestamps
            while requests and requests[0] < window_start:
                requests.popleft()

            # If no requests left, remove the IP entry
            if not requests:
                del self._requests[ip]

    def _get_client_ip(self, request: Request) -> str:
        """
        Extract client IP from request.

        Only trusts X-Forwarded-For and X-Real-IP headers when the immediate
        client IP is in the trusted_proxies list. This prevents IP spoofing
        attacks where malicious clients set fake headers to bypass rate limiting.
        """
        # Get the direct client IP first
        direct_ip = request.client.host if request.client else "unknown"

        # Only trust proxy headers if the direct connection is from a trusted proxy
        if direct_ip != "unknown" and self._is_trusted_proxy(direct_ip):
            # Check for X-Forwarded-For header (common in load balancer setups)
            x_forwarded_for = request.headers.get("X-Forwarded-For")
            if x_forwarded_for:
                # Take the first IP in the chain (original client IP)
                return x_forwarded_for.split(",")[0].strip()

            # Check for X-Real-IP header
            x_real_ip = request.headers.get("X-Real-IP")
            if x_real_ip:
                return x_real_ip

        # Use direct client IP (don't trust headers from untrusted sources)
        return direct_ip

    def _cleanup_old_requests(self, ip: str, now: float) -> None:
        """Remove request timestamps older than the window."""
        window_start = now - self.config.refresh_endpoint_window
        requests = self._requests[ip]

        # Remove old timestamps from the left side of the deque
        while requests and requests[0] < window_start:
            requests.popleft()

    def is_rate_limited(self, request: Request) -> tuple[bool, dict[str, int]]:
        """
        Check if the request should be rate limited.

        Args:
            request: The FastAPI request object

        Returns:
            Tuple of (is_limited: bool, headers: dict)
            Headers contain rate limit information for the response.
        """
        if not self.config.enabled:
            return False, {}

        ip = self._get_client_ip(request)
        now = datetime.now(UTC).timestamp()

        # Global cleanup of stale IPs to prevent memory leaks
        self._cleanup_stale_ips(now)

        # Clean up old requests for current IP
        self._cleanup_old_requests(ip, now)

        requests = self._requests[ip]
        current_count = len(requests)

        # Calculate headers
        remaining = max(0, self.config.refresh_endpoint_limit - current_count)
        reset_time = int(now + self.config.refresh_endpoint_window)

        headers = {
            "X-RateLimit-Limit": self.config.refresh_endpoint_limit,
            "X-RateLimit-Remaining": remaining,
            "X-RateLimit-Reset": reset_time,
        }

        if current_count >= self.config.refresh_endpoint_limit:
            logfire.warn(
                "Rate limit exceeded",
                extra={"ip": ip, "count": current_count, "limit": self.config.refresh_endpoint_limit},
            )
            return True, headers

        # Record this request
        requests.append(now)

        # Update remaining after recording
        headers["X-RateLimit-Remaining"] = max(0, self.config.refresh_endpoint_limit - len(requests))

        return False, headers

    def reset(self, ip: str | None = None) -> None:
        """
        Reset rate limit counters.

        Args:
            ip: Specific IP to reset, or None to reset all
        """
        if ip:
            self._requests.pop(ip, None)
        else:
            self._requests.clear()


# Global rate limiter instance
_rate_limiter: RateLimiter | None = None


def get_rate_limiter(config: RateLimitConfig) -> RateLimiter:
    """Get or create the global rate limiter instance."""
    global _rate_limiter  # noqa: PLW0603
    if _rate_limiter is None:
        _rate_limiter = RateLimiter(config)
    return _rate_limiter


def rate_limit_dependency(config: RateLimitConfig) -> Callable[[Request], Awaitable[None]]:
    """
    Create a FastAPI dependency for rate limiting.

    Usage:
        @router.post("/refresh")
        async def refresh(
            request: Request,
            _: None = Depends(rate_limit_dependency(config.rate_limit))
        ):
            ...
    """

    async def check_rate_limit(request: Request) -> None:
        limiter = get_rate_limiter(config)
        is_limited, headers = limiter.is_rate_limited(request)

        if is_limited:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests. Please try again later.",
                headers={k: str(v) for k, v in headers.items()},
            )

    return check_rate_limit


type _AsyncEndpoint[**P, T] = Callable[P, Awaitable[T]]


def rate_limit[**P, T](limit: int, window: int) -> Callable[[_AsyncEndpoint[P, T]], _AsyncEndpoint[P, T]]:
    """
    Decorator for rate limiting endpoints.

    Args:
        limit: Maximum number of requests per window
        window: Window size in seconds

    Usage:
        @router.post("/refresh")
        @rate_limit(limit=10, window=60)
        async def refresh():
            ...
    """

    def decorator[**Params, Result](func: _AsyncEndpoint[Params, Result]) -> _AsyncEndpoint[Params, Result]:
        @wraps(func)
        async def wrapper(*args: Params.args, **kwargs: Params.kwargs) -> Result:
            # Find the request object in args or kwargs
            request = cast(Request | None, kwargs.get("request"))
            if request is None:
                for arg in args:
                    if isinstance(arg, Request):
                        request = arg
                        break

            if request is not None:
                # Create a temporary config for this decorator
                config = RateLimitConfig(
                    refresh_endpoint_limit=limit,
                    refresh_endpoint_window=window,
                    enabled=True,
                )
                limiter = RateLimiter(config)
                is_limited, headers = limiter.is_rate_limited(request)

                if is_limited:
                    raise HTTPException(
                        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                        detail="Too many requests. Please try again later.",
                        headers={k: str(v) for k, v in headers.items()},
                    )

            return await func(*args, **kwargs)

        return wrapper

    return decorator


async def check_refresh_rate_limit(
    request: Request,
    config: RateLimitConfig,
) -> dict[str, int]:
    """
    Check rate limit for the refresh endpoint.

    Args:
        request: The FastAPI request
        config: Rate limit configuration

    Returns:
        Rate limit headers to include in response

    Raises:
        HTTPException: 429 if rate limited
    """
    limiter = get_rate_limiter(config)
    is_limited, headers = limiter.is_rate_limited(request)

    if is_limited:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many requests. Please try again later.",
            headers={k: str(v) for k, v in headers.items()},
        )

    return headers
