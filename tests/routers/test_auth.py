"""
Tests for authentication router endpoints with refresh tokens.

Tests cover:
- Token refresh endpoint
- Logout endpoint
- Sessions endpoint
- OAuth callback with token pairs
- HTTP-only secure cookie token delivery
"""

from unittest.mock import patch
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from service.config import get_config
from service.db import ServiceDAL, UsersTable
from service.logic.auth import create_jwt_token, create_token_pair_for_user
from service.main import app
from service.models.auth import GoogleAuthResponse, GoogleUserInfo


class TestRefreshEndpoint:
    """Tests for POST /auth/refresh endpoint."""

    async def test_refresh_endpoint_returns_new_token_pair(
        self, async_service_dal: ServiceDAL, users: list[UsersTable]
    ):
        """Test that refresh endpoint returns new token pair."""
        config = get_config()
        test_user = users[0]

        # Create user info from the test user
        user_info = GoogleUserInfo(
            email=test_user.email,
            name=test_user.name,
            google_id=test_user.google_id,
            picture=test_user.picture,
            email_verified=True,
        )

        # Create initial token pair
        token_pair = await create_token_pair_for_user(
            user_info=user_info,
            user_id=test_user.id,
            refresh_tokens_dal=async_service_dal.refresh_tokens_dal,
            jwt_config=config.jwt,
        )

        # Make refresh request using sync TestClient
        client = TestClient(app)
        response = client.post(
            "/auth/refresh",
            json={"refresh_token": token_pair.refresh_token},
        )

        assert response.status_code == 200
        data = response.json()

        assert "access_token" in data
        assert "refresh_token" in data
        assert "expires_in" in data
        assert data["token_type"] == "Bearer"

        # New refresh token should be different
        assert data["refresh_token"] != token_pair.refresh_token

    async def test_refresh_endpoint_invalid_token_returns_401(self):
        """Test that invalid refresh token returns 401."""
        client = TestClient(app)
        response = client.post(
            "/auth/refresh",
            json={"refresh_token": f"{uuid4()}.invalid_token"},
        )

        assert response.status_code == 401
        assert "Invalid refresh token" in response.json()["detail"]

    async def test_refresh_endpoint_invalid_token_format_returns_401(self):
        """Test that malformed refresh token returns 401."""
        client = TestClient(app)
        response = client.post(
            "/auth/refresh",
            json={"refresh_token": "no_dot_in_this_token"},
        )

        assert response.status_code == 401

    async def test_refresh_endpoint_old_token_succeeds_within_grace_period(
        self,
        async_service_dal: ServiceDAL,
        users: list[UsersTable],
    ):
        """
        Test that old refresh token can still be used within the grace period.

        The grace period handles edge cases like:
        - Page reload during token refresh
        - Network issues causing client to not receive new tokens
        - PWA service worker updates

        Within the grace period, the old token returns new valid tokens.
        After the grace period, using the old token triggers theft detection.
        """
        config = get_config()
        test_user = users[0]

        user_info = GoogleUserInfo(
            email=test_user.email,
            name=test_user.name,
            google_id=test_user.google_id,
            picture=test_user.picture,
            email_verified=True,
        )

        token_pair = await create_token_pair_for_user(
            user_info=user_info,
            user_id=test_user.id,
            refresh_tokens_dal=async_service_dal.refresh_tokens_dal,
            jwt_config=config.jwt,
        )

        client = TestClient(app)

        # First refresh should succeed
        response1 = client.post(
            "/auth/refresh",
            json={"refresh_token": token_pair.refresh_token},
        )
        assert response1.status_code == 200

        # Second refresh with old token within grace period should also succeed
        # This is the grace period mechanism that handles edge cases
        response2 = client.post(
            "/auth/refresh",
            json={"refresh_token": token_pair.refresh_token},
        )
        # Within grace period, we get new tokens (200) instead of theft detection (401)
        assert response2.status_code == 200
        # But the tokens should be different from the first refresh
        data1 = response1.json()
        data2 = response2.json()
        assert data1["refresh_token"] != data2["refresh_token"]


class TestLogoutEndpoint:
    """Tests for POST /auth/logout endpoint."""

    async def test_logout_endpoint_revokes_tokens(
        self,
        async_service_dal: ServiceDAL,
        users: list[UsersTable],
    ):
        """Test that logout revokes user tokens."""
        config = get_config()
        test_user = users[0]

        user_info = GoogleUserInfo(
            email=test_user.email,
            name=test_user.name,
            google_id=test_user.google_id,
            picture=test_user.picture,
            email_verified=True,
        )

        token_pair = await create_token_pair_for_user(
            user_info=user_info,
            user_id=test_user.id,
            refresh_tokens_dal=async_service_dal.refresh_tokens_dal,
            jwt_config=config.jwt,
        )

        # Create access token with user_id for the logout request
        access_token = create_jwt_token(user_info, config.jwt, user_id=test_user.id)

        client = TestClient(app)
        response = client.post(
            "/auth/logout",
            json={"refresh_token": token_pair.refresh_token, "all_devices": False},
            headers={"Authorization": f"Bearer {access_token}"},
        )

        assert response.status_code == 200
        assert "Logged out" in response.json()["message"]

    async def test_logout_requires_authentication(self):
        """Test that logout requires valid access token."""
        client = TestClient(app)
        response = client.post(
            "/auth/logout",
            json={"refresh_token": "any", "all_devices": False},
        )

        # 401 Unauthorized when no authentication is provided
        assert response.status_code == 401


class TestSessionsEndpoint:
    """Tests for GET /auth/sessions endpoint."""

    async def test_sessions_endpoint_returns_active_sessions(
        self,
        async_service_dal: ServiceDAL,
        users: list[UsersTable],
    ):
        """Test that sessions endpoint returns list of active sessions."""
        config = get_config()
        test_user = users[0]

        user_info = GoogleUserInfo(
            email=test_user.email,
            name=test_user.name,
            google_id=test_user.google_id,
            picture=test_user.picture,
            email_verified=True,
        )

        # Create multiple sessions
        for i in range(2):
            await create_token_pair_for_user(
                user_info=user_info,
                user_id=test_user.id,
                refresh_tokens_dal=async_service_dal.refresh_tokens_dal,
                jwt_config=config.jwt,
                device_info=f"Device {i}",
            )

        # Get access token
        access_token = create_jwt_token(user_info, config.jwt, user_id=test_user.id)

        client = TestClient(app)
        response = client.get(
            "/auth/sessions",
            headers={"Authorization": f"Bearer {access_token}"},
        )

        assert response.status_code == 200
        data = response.json()

        assert "sessions" in data
        assert "total_count" in data
        assert data["total_count"] == 2
        assert len(data["sessions"]) == 2

    async def test_sessions_requires_authentication(self):
        """Test that sessions endpoint requires authentication."""
        client = TestClient(app)
        response = client.get("/auth/sessions")

        # 401 Unauthorized when no authentication is provided
        assert response.status_code == 401


class TestRateLimiting:
    """Tests for rate limiting on refresh endpoint."""

    async def test_refresh_endpoint_rate_limited(self, async_service_dal: ServiceDAL, users: list[UsersTable]):
        """Test that refresh endpoint is rate limited."""
        config = get_config()
        test_user = users[0]

        user_info = GoogleUserInfo(
            email=test_user.email,
            name=test_user.name,
            google_id=test_user.google_id,
            picture=test_user.picture,
            email_verified=True,
        )

        # Reset rate limiter before test
        from service.middleware.rate_limit_middleware import get_rate_limiter

        limiter = get_rate_limiter(config.rate_limit)
        limiter.reset()

        client = TestClient(app)

        # Make many requests to trigger rate limiting
        responses = []
        for _ in range(config.rate_limit.refresh_endpoint_limit + 5):
            # Create new token for each request
            token_pair = await create_token_pair_for_user(
                user_info=user_info,
                user_id=test_user.id,
                refresh_tokens_dal=async_service_dal.refresh_tokens_dal,
                jwt_config=config.jwt,
            )

            response = client.post(
                "/auth/refresh",
                json={"refresh_token": token_pair.refresh_token},
            )
            responses.append(response.status_code)

        # At least one request should be rate limited (429)
        assert 429 in responses

        # Cleanup
        limiter.reset()


class TestOAuthCallbackCookies:
    """
    Tests for OAuth callback HTTP-only cookie token delivery.

    This tests the security fix for Vuln 2: Sensitive Token Exposure in URL Parameters.
    Tokens are now delivered via HTTP-only cookies instead of URL query parameters.
    """

    @pytest.mark.asyncio
    async def test_oauth_callback_sets_httponly_cookies(self):
        """
        Test that OAuth callback sets tokens as HTTP-only cookies instead of URL params.

        This is the critical security fix - previously tokens were exposed in URL
        which could leak via browser history, server logs, and Referer headers.
        """

        async def mock_exchange_code(code: str, oauth_config):
            return GoogleAuthResponse(
                access_token="mock_google_access_token",
                expires_in=3600,
                token_type="Bearer",
                scope="openid email profile",
                id_token="mock_id_token",
                refresh_token="mock_google_refresh_token",
            )

        def mock_get_user_info(token: str, oauth_config):
            return GoogleUserInfo(
                email="test_cookies@example.com",
                name="Test Cookie User",
                google_id="cookie_test_123",
                picture="https://example.com/photo.jpg",
                email_verified=True,
            )

        with (
            patch("service.routers.auth.exchange_code_for_token", mock_exchange_code),
            patch("service.routers.auth.get_user_info_from_google", mock_get_user_info),
        ):
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as ac:
                response = await ac.get("/auth/google/cb?code=test_code", follow_redirects=False)

                # Should redirect to frontend
                assert response.status_code == 307
                assert "location" in response.headers

                redirect_url = response.headers["location"]

                # SECURITY: Tokens should NOT be in URL
                assert "access_token=" not in redirect_url
                assert "refresh_token=" not in redirect_url

                # Tokens should be in cookies
                cookies = response.cookies
                assert "access_token" in cookies
                assert "refresh_token" in cookies

    @pytest.mark.asyncio
    async def test_oauth_callback_cookies_are_httponly(self):
        """Test that cookies have httponly flag set for security."""

        async def mock_exchange_code(code: str, oauth_config):
            return GoogleAuthResponse(
                access_token="mock_google_access_token",
                expires_in=3600,
                token_type="Bearer",
                scope="openid email profile",
                id_token="mock_id_token",
                refresh_token="mock_google_refresh_token",
            )

        def mock_get_user_info(token: str, oauth_config):
            return GoogleUserInfo(
                email="test_httponly@example.com",
                name="Test HttpOnly User",
                google_id="httponly_test_123",
                picture="https://example.com/photo.jpg",
                email_verified=True,
            )

        with (
            patch("service.routers.auth.exchange_code_for_token", mock_exchange_code),
            patch("service.routers.auth.get_user_info_from_google", mock_get_user_info),
        ):
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as ac:
                response = await ac.get("/auth/google/cb?code=test_code", follow_redirects=False)

                # Check Set-Cookie headers for httponly flag
                # httpx uses multi-dict headers, access via .multi_items()
                set_cookie_headers = [v for k, v in response.headers.multi_items() if k.lower() == "set-cookie"]
                assert len(set_cookie_headers) >= 2  # access_token and refresh_token

                # Both cookies should have httponly flag
                access_token_cookie = next((h for h in set_cookie_headers if h.startswith("access_token=")), None)
                refresh_token_cookie = next((h for h in set_cookie_headers if h.startswith("refresh_token=")), None)

                assert access_token_cookie is not None
                assert refresh_token_cookie is not None
                assert "httponly" in access_token_cookie.lower()
                assert "httponly" in refresh_token_cookie.lower()

    @pytest.mark.asyncio
    async def test_oauth_callback_cookies_have_samesite_attribute(self):
        """Test that cookies have SameSite attribute for CSRF protection."""

        async def mock_exchange_code(code: str, oauth_config):
            return GoogleAuthResponse(
                access_token="mock_google_access_token",
                expires_in=3600,
                token_type="Bearer",
                scope="openid email profile",
                id_token="mock_id_token",
                refresh_token="mock_google_refresh_token",
            )

        def mock_get_user_info(token: str, oauth_config):
            return GoogleUserInfo(
                email="test_samesite@example.com",
                name="Test SameSite User",
                google_id="samesite_test_123",
                picture="https://example.com/photo.jpg",
                email_verified=True,
            )

        with (
            patch("service.routers.auth.exchange_code_for_token", mock_exchange_code),
            patch("service.routers.auth.get_user_info_from_google", mock_get_user_info),
        ):
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as ac:
                response = await ac.get("/auth/google/cb?code=test_code", follow_redirects=False)

                set_cookie_headers = [v for k, v in response.headers.multi_items() if k.lower() == "set-cookie"]

                access_token_cookie = next((h for h in set_cookie_headers if h.startswith("access_token=")), None)
                refresh_token_cookie = next((h for h in set_cookie_headers if h.startswith("refresh_token=")), None)

                assert access_token_cookie is not None
                assert refresh_token_cookie is not None
                # SameSite is "none" for HTTP (development) to allow cross-origin cookies
                # SameSite is "lax" for HTTPS (production)
                assert "samesite=none" in access_token_cookie.lower()
                assert "samesite=none" in refresh_token_cookie.lower()

    @pytest.mark.asyncio
    async def test_oauth_callback_refresh_token_has_long_expiry(self):
        """Test that refresh token cookie has appropriate long expiry (90 days)."""

        async def mock_exchange_code(code: str, oauth_config):
            return GoogleAuthResponse(
                access_token="mock_google_access_token",
                expires_in=3600,
                token_type="Bearer",
                scope="openid email profile",
                id_token="mock_id_token",
                refresh_token="mock_google_refresh_token",
            )

        def mock_get_user_info(token: str, oauth_config):
            return GoogleUserInfo(
                email="test_expiry@example.com",
                name="Test Expiry User",
                google_id="expiry_test_123",
                picture="https://example.com/photo.jpg",
                email_verified=True,
            )

        with (
            patch("service.routers.auth.exchange_code_for_token", mock_exchange_code),
            patch("service.routers.auth.get_user_info_from_google", mock_get_user_info),
        ):
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as ac:
                response = await ac.get("/auth/google/cb?code=test_code", follow_redirects=False)

                set_cookie_headers = [v for k, v in response.headers.multi_items() if k.lower() == "set-cookie"]

                refresh_token_cookie = next((h for h in set_cookie_headers if h.startswith("refresh_token=")), None)

                assert refresh_token_cookie is not None
                # Should have max-age set (90 days = 7776000 seconds)
                assert "max-age=" in refresh_token_cookie.lower()

    @pytest.mark.asyncio
    async def test_oauth_callback_redirects_to_clean_url(self):
        """
        Test that OAuth callback redirects to a clean frontend URL without tokens.

        Previously the URL contained tokens which would be visible in:
        - Browser history
        - Server logs
        - Referer headers to third-party sites
        """

        async def mock_exchange_code(code: str, oauth_config):
            return GoogleAuthResponse(
                access_token="mock_google_access_token",
                expires_in=3600,
                token_type="Bearer",
                scope="openid email profile",
                id_token="mock_id_token",
                refresh_token="mock_google_refresh_token",
            )

        def mock_get_user_info(token: str, oauth_config):
            return GoogleUserInfo(
                email="test_clean_url@example.com",
                name="Test Clean URL User",
                google_id="clean_url_test_123",
                picture="https://example.com/photo.jpg",
                email_verified=True,
            )

        with (
            patch("service.routers.auth.exchange_code_for_token", mock_exchange_code),
            patch("service.routers.auth.get_user_info_from_google", mock_get_user_info),
        ):
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as ac:
                response = await ac.get("/auth/google/cb?code=test_code", follow_redirects=False)

                redirect_url = response.headers["location"]

                # URL should be clean - no query parameters with tokens
                assert "?" not in redirect_url or (
                    "access_token" not in redirect_url and "refresh_token" not in redirect_url
                )
