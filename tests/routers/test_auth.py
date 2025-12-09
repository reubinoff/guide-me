"""
Tests for authentication router endpoints with refresh tokens.

Tests cover:
- Token refresh endpoint
- Logout endpoint
- Sessions endpoint
- OAuth callback with token pairs
"""

from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from service.config import get_config
from service.db import ServiceDAL, UsersTable
from service.logic.auth import create_jwt_token, create_token_pair_for_user
from service.main import app
from service.models.auth import GoogleUserInfo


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

    async def test_refresh_endpoint_old_token_invalid_after_rotation(
        self,
        async_service_dal: ServiceDAL,
        users: list[UsersTable],
    ):
        """Test that old refresh token is invalid after rotation."""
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

        # Second refresh with old token should fail (theft detection)
        response2 = client.post(
            "/auth/refresh",
            json={"refresh_token": token_pair.refresh_token},
        )
        assert response2.status_code == 401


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

        assert response.status_code == 403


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

        assert response.status_code == 403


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
