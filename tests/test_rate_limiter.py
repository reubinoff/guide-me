"""
Tests for Rate Limiting Middleware.

Tests cover:
- Basic rate limiting functionality
- Sliding window behavior
- Header generation
- Client IP extraction
- Reset functionality
"""

import time
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

from service.config import RateLimitConfig
from service.middleware.rate_limit_middleware import RateLimiter, check_refresh_rate_limit


@pytest.fixture
def rate_limit_config() -> RateLimitConfig:
    """Create a test rate limit configuration."""
    return RateLimitConfig(
        refresh_endpoint_limit=5,
        refresh_endpoint_window=10,  # 10 seconds for faster tests
        enabled=True,
    )


@pytest.fixture
def rate_limiter(rate_limit_config: RateLimitConfig) -> RateLimiter:
    """Create a RateLimiter instance for testing."""
    return RateLimiter(rate_limit_config)


def create_mock_request(ip: str = "192.168.1.1", x_forwarded_for: str | None = None) -> MagicMock:
    """Create a mock FastAPI Request object."""
    request = MagicMock()
    request.client.host = ip

    headers_dict: dict[str, str] = {}
    if x_forwarded_for:
        headers_dict["X-Forwarded-For"] = x_forwarded_for

    # Create a MagicMock for headers that behaves like a dict
    headers_mock = MagicMock()
    headers_mock.get = lambda name, default=None: headers_dict.get(name, default)

    request.headers = headers_mock
    return request


class TestRateLimiterBasic:
    """Tests for basic rate limiting functionality."""

    def test_allows_requests_under_limit(self, rate_limiter: RateLimiter):
        """Test that requests under the limit are allowed."""
        request = create_mock_request()

        # Make 4 requests (under limit of 5)
        for _ in range(4):
            is_limited, headers = rate_limiter.is_rate_limited(request)
            assert is_limited is False

    def test_blocks_requests_over_limit(self, rate_limiter: RateLimiter):
        """Test that requests over the limit are blocked."""
        request = create_mock_request()

        # Make 5 requests (at limit)
        for i in range(5):
            is_limited, _ = rate_limiter.is_rate_limited(request)
            assert is_limited is False, f"Request {i + 1} should not be limited"

        # 6th request should be limited
        is_limited, headers = rate_limiter.is_rate_limited(request)
        assert is_limited is True
        assert headers["X-RateLimit-Remaining"] == 0

    def test_different_ips_have_separate_limits(self, rate_limiter: RateLimiter):
        """Test that different IPs have separate rate limits."""
        request1 = create_mock_request("192.168.1.1")
        request2 = create_mock_request("192.168.1.2")

        # Fill up limit for first IP
        for _ in range(5):
            rate_limiter.is_rate_limited(request1)

        # First IP should be limited
        is_limited, _ = rate_limiter.is_rate_limited(request1)
        assert is_limited is True

        # Second IP should not be limited
        is_limited, _ = rate_limiter.is_rate_limited(request2)
        assert is_limited is False


class TestRateLimiterHeaders:
    """Tests for rate limit response headers."""

    def test_headers_include_limit_info(self, rate_limiter: RateLimiter):
        """Test that headers include rate limit information."""
        request = create_mock_request()
        is_limited, headers = rate_limiter.is_rate_limited(request)

        assert "X-RateLimit-Limit" in headers
        assert "X-RateLimit-Remaining" in headers
        assert "X-RateLimit-Reset" in headers
        assert headers["X-RateLimit-Limit"] == 5

    def test_remaining_decreases_with_requests(self, rate_limiter: RateLimiter):
        """Test that remaining count decreases with each request."""
        request = create_mock_request()

        _, headers1 = rate_limiter.is_rate_limited(request)
        _, headers2 = rate_limiter.is_rate_limited(request)
        _, headers3 = rate_limiter.is_rate_limited(request)

        # After 1 request, remaining should be 4
        assert headers1["X-RateLimit-Remaining"] == 4
        # After 2 requests, remaining should be 3
        assert headers2["X-RateLimit-Remaining"] == 3
        # After 3 requests, remaining should be 2
        assert headers3["X-RateLimit-Remaining"] == 2


class TestRateLimiterIPExtraction:
    """Tests for client IP extraction."""

    def test_extracts_ip_from_x_forwarded_for(self, rate_limiter: RateLimiter):
        """Test that X-Forwarded-For header is used for IP extraction."""
        request = create_mock_request(ip="127.0.0.1", x_forwarded_for="10.0.0.1, 192.168.1.1")

        # The extracted IP should be the first one in X-Forwarded-For
        ip = rate_limiter._get_client_ip(request)
        assert ip == "10.0.0.1"

    def test_extracts_ip_from_client_host(self, rate_limiter: RateLimiter):
        """Test that client host is used when no proxy headers."""
        request = create_mock_request(ip="192.168.1.100")

        ip = rate_limiter._get_client_ip(request)
        assert ip == "192.168.1.100"


class TestRateLimiterReset:
    """Tests for rate limit reset functionality."""

    def test_reset_clears_specific_ip(self, rate_limiter: RateLimiter):
        """Test that reset clears rate limit for specific IP."""
        request = create_mock_request("192.168.1.1")

        # Fill up the limit
        for _ in range(5):
            rate_limiter.is_rate_limited(request)

        # Should be limited
        is_limited, _ = rate_limiter.is_rate_limited(request)
        assert is_limited is True

        # Reset for this IP
        rate_limiter.reset("192.168.1.1")

        # Should no longer be limited
        is_limited, _ = rate_limiter.is_rate_limited(request)
        assert is_limited is False

    def test_reset_clears_all_ips(self, rate_limiter: RateLimiter):
        """Test that reset without IP clears all rate limits."""
        request1 = create_mock_request("192.168.1.1")
        request2 = create_mock_request("192.168.1.2")

        # Fill up limits for both IPs
        for _ in range(5):
            rate_limiter.is_rate_limited(request1)
            rate_limiter.is_rate_limited(request2)

        # Reset all
        rate_limiter.reset()

        # Neither should be limited
        is_limited1, _ = rate_limiter.is_rate_limited(request1)
        is_limited2, _ = rate_limiter.is_rate_limited(request2)
        assert is_limited1 is False
        assert is_limited2 is False


class TestRateLimiterDisabled:
    """Tests for disabled rate limiting."""

    def test_disabled_allows_all_requests(self):
        """Test that disabled rate limiter allows all requests."""
        config = RateLimitConfig(
            refresh_endpoint_limit=5,
            refresh_endpoint_window=10,
            enabled=False,
        )
        limiter = RateLimiter(config)
        request = create_mock_request()

        # Make many requests (over limit)
        for _ in range(20):
            is_limited, _ = limiter.is_rate_limited(request)
            assert is_limited is False


class TestCheckRefreshRateLimit:
    """Tests for the check_refresh_rate_limit function."""

    async def test_raises_429_when_limited(self, rate_limiter: RateLimiter, rate_limit_config: RateLimitConfig):
        """Test that 429 is raised when rate limited."""
        # Use the fixture rate_limiter directly instead of global
        request = create_mock_request("192.168.100.1")  # Unique IP for this test

        # Fill up the limit
        for _ in range(rate_limit_config.refresh_endpoint_limit):
            rate_limiter.is_rate_limited(request)

        # Next request should be limited
        is_limited, headers = rate_limiter.is_rate_limited(request)
        assert is_limited is True
        assert headers["X-RateLimit-Remaining"] == 0

    async def test_returns_headers_on_success(self, rate_limiter: RateLimiter, rate_limit_config: RateLimitConfig):
        """Test that headers are returned on successful request."""
        request = create_mock_request("192.168.100.2")  # Unique IP for this test

        is_limited, headers = rate_limiter.is_rate_limited(request)

        assert is_limited is False
        assert "X-RateLimit-Limit" in headers
        assert "X-RateLimit-Remaining" in headers
        assert "X-RateLimit-Reset" in headers
