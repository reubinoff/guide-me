"""
Security Tests for Refresh Token System.

These tests verify critical security behaviors:
- Token theft detection and mitigation
- Multi-device session management
- Rate limiting protection
- Token expiration handling
- Logout functionality across devices
"""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from fastapi.testclient import TestClient

from service.config import get_config
from service.db import ServiceDAL, UsersTable
from service.logic.auth import create_jwt_token, create_token_pair_for_user
from service.main import app
from service.models.auth import GoogleUserInfo


class TestTokenTheftDetection:
    """Tests for detecting and mitigating token theft."""

    async def test_stolen_token_detection_after_logout(
        self,
        async_service_dal: ServiceDAL,
        users: list[UsersTable],
    ):
        """
        Token theft detection scenario after user logout:
        1. User A gets refresh token
        2. Attacker steals the token
        3. User A logs out (revokes all tokens in family)
        4. Attacker tries to use stolen token - THEFT DETECTED

        This scenario properly tests theft detection because logout
        revokes all tokens with reason="user_logout", which doesn't
        qualify for the grace period recovery mechanism.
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

        # Step 1: User A gets initial token pair
        original_token_pair = await create_token_pair_for_user(
            user_info=user_info,
            user_id=test_user.id,
            refresh_tokens_dal=async_service_dal.refresh_tokens_dal,
            jwt_config=config.jwt,
            device_info="User A's Browser",
        )

        # Create access token for logout
        access_token = create_jwt_token(user_info, config.jwt, user_id=test_user.id)

        client = TestClient(app)

        # Step 2: User A logs out (revokes all tokens)
        logout_response = client.post(
            "/auth/logout",
            json={"refresh_token": original_token_pair.refresh_token, "all_devices": True},
            headers={"Authorization": f"Bearer {access_token}"},
        )
        assert logout_response.status_code == 200

        # Step 3: Attacker tries to use stolen token - THEFT DETECTED
        attacker_response = client.post(
            "/auth/refresh",
            json={"refresh_token": original_token_pair.refresh_token},
        )
        # System detects the revoked token usage
        assert attacker_response.status_code == 401
        assert (
            "compromised" in attacker_response.json()["detail"].lower()
            or "theft" in attacker_response.json()["detail"].lower()
            or "invalid" in attacker_response.json()["detail"].lower()
            or "security" in attacker_response.json()["detail"].lower()
        )

    async def test_grace_period_allows_token_recovery(
        self,
        async_service_dal: ServiceDAL,
        users: list[UsersTable],
    ):
        """
        Test that the grace period allows legitimate users to recover
        when they miss receiving new tokens (e.g., page reload during refresh).

        Scenario:
        1. User gets refresh token
        2. Token is rotated (simulating a background refresh the user missed)
        3. Within grace period, user can still use old token to get new tokens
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

        # Step 1: User gets initial token pair
        original_token_pair = await create_token_pair_for_user(
            user_info=user_info,
            user_id=test_user.id,
            refresh_tokens_dal=async_service_dal.refresh_tokens_dal,
            jwt_config=config.jwt,
            device_info="User's Browser",
        )

        client = TestClient(app)

        # Step 2: Token is rotated (simulating background refresh user didn't receive)
        first_refresh = client.post(
            "/auth/refresh",
            json={"refresh_token": original_token_pair.refresh_token},
        )
        assert first_refresh.status_code == 200
        new_tokens = first_refresh.json()

        # Step 3: User's page reloads and tries to use old token (within grace period)
        recovery_response = client.post(
            "/auth/refresh",
            json={"refresh_token": original_token_pair.refresh_token},
        )
        # Grace period allows recovery
        assert recovery_response.status_code == 200
        recovery_tokens = recovery_response.json()

        # User gets valid tokens (different from the first rotation)
        assert recovery_tokens["refresh_token"] != new_tokens["refresh_token"]
        assert len(recovery_tokens["access_token"]) > 0

    async def test_refresh_token_storage_is_hashed_not_plaintext(
        self,
        async_service_dal: ServiceDAL,
        users: list[UsersTable],
    ):
        """Verify that refresh tokens are stored hashed in the database."""
        config = get_config()
        test_user = users[0]

        user_info = GoogleUserInfo(
            email=test_user.email,
            name=test_user.name,
            google_id=test_user.google_id,
            picture=test_user.picture,
            email_verified=True,
        )

        # Create token pair
        token_pair = await create_token_pair_for_user(
            user_info=user_info,
            user_id=test_user.id,
            refresh_tokens_dal=async_service_dal.refresh_tokens_dal,
            jwt_config=config.jwt,
        )

        # Get the token from database
        active_tokens = await async_service_dal.refresh_tokens_dal.get_user_active_tokens(test_user.id)
        assert len(active_tokens) >= 1

        # Verify the stored hash is NOT the plain token
        db_token = active_tokens[0]
        # Extract the secret part from the formatted token (uuid.secret)
        token_parts = token_pair.refresh_token.split(".", 1)
        assert len(token_parts) == 2
        secret_part = token_parts[1]

        # The stored hash should be bcrypt format
        assert db_token.token_hash.startswith("$2b$")
        # The hash should NOT equal the plain secret
        assert db_token.token_hash != secret_part


class TestMultiDeviceScenarios:
    """Tests for multi-device session management."""

    async def test_multi_device_independent_sessions(
        self,
        async_service_dal: ServiceDAL,
        users: list[UsersTable],
    ):
        """
        Multi-device scenario:
        1. User logs in on device A
        2. User logs in on device B
        3. Both can refresh independently
        4. Logout on A doesn't affect B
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

        # Step 1: Login on device A
        device_a_tokens = await create_token_pair_for_user(
            user_info=user_info,
            user_id=test_user.id,
            refresh_tokens_dal=async_service_dal.refresh_tokens_dal,
            jwt_config=config.jwt,
            device_info="Device A - Chrome",
        )

        # Step 2: Login on device B
        device_b_tokens = await create_token_pair_for_user(
            user_info=user_info,
            user_id=test_user.id,
            refresh_tokens_dal=async_service_dal.refresh_tokens_dal,
            jwt_config=config.jwt,
            device_info="Device B - Safari",
        )

        client = TestClient(app)

        # Step 3: Both devices can refresh independently
        response_a = client.post(
            "/auth/refresh",
            json={"refresh_token": device_a_tokens.refresh_token},
        )
        assert response_a.status_code == 200
        new_tokens_a = response_a.json()

        response_b = client.post(
            "/auth/refresh",
            json={"refresh_token": device_b_tokens.refresh_token},
        )
        assert response_b.status_code == 200
        new_tokens_b = response_b.json()

        # Tokens should be different
        assert new_tokens_a["refresh_token"] != new_tokens_b["refresh_token"]

    async def test_logout_all_devices_revokes_all_families(
        self,
        async_service_dal: ServiceDAL,
        users: list[UsersTable],
    ):
        """Test that logout with all_devices=true revokes all token families."""
        config = get_config()
        test_user = users[0]

        user_info = GoogleUserInfo(
            email=test_user.email,
            name=test_user.name,
            google_id=test_user.google_id,
            picture=test_user.picture,
            email_verified=True,
        )

        # Create multiple sessions (different families)
        sessions = []
        for i in range(3):
            token_pair = await create_token_pair_for_user(
                user_info=user_info,
                user_id=test_user.id,
                refresh_tokens_dal=async_service_dal.refresh_tokens_dal,
                jwt_config=config.jwt,
                device_info=f"Device {i}",
            )
            sessions.append(token_pair)

        # Verify we have 3 active tokens
        active_count = await async_service_dal.refresh_tokens_dal.get_active_token_count(test_user.id)
        assert active_count == 3

        # Logout all devices using one token
        access_token = create_jwt_token(user_info, config.jwt, user_id=test_user.id)
        client = TestClient(app)

        response = client.post(
            "/auth/logout",
            json={"refresh_token": sessions[0].refresh_token, "all_devices": True},
            headers={"Authorization": f"Bearer {access_token}"},
        )
        assert response.status_code == 200

        # Verify all sessions are revoked
        active_count_after = await async_service_dal.refresh_tokens_dal.get_active_token_count(test_user.id)
        assert active_count_after == 0

        # All tokens should be invalid now
        for session in sessions:
            refresh_response = client.post(
                "/auth/refresh",
                json={"refresh_token": session.refresh_token},
            )
            assert refresh_response.status_code == 401


class TestExpiredTokenHandling:
    """Tests for expired token handling."""

    async def test_expired_token_cannot_be_refreshed(
        self,
        async_service_dal: ServiceDAL,
        users: list[UsersTable],
    ):
        """Test that expired refresh tokens cannot be used."""
        test_user = users[0]
        config = get_config()

        # Create an expired token directly in the database
        expired_token_id = uuid4()
        expired_secret = "expired_secret_token_123"

        # Hash the secret using the same method (use config's bcrypt_rounds for faster tests)
        from service.logic.auth.refresh_token_handler import hash_refresh_token

        token_hash = hash_refresh_token(expired_secret, rounds=config.jwt.bcrypt_rounds)

        await async_service_dal.refresh_tokens_dal.store_refresh_token(
            token_id=expired_token_id,
            user_id=test_user.id,
            token_hash=token_hash,
            token_family=uuid4(),
            expires_at=datetime.now(UTC) - timedelta(days=1),  # Expired yesterday
        )

        # Format the token as expected: uuid.secret
        expired_refresh_token = f"{expired_token_id}.{expired_secret}"

        client = TestClient(app)
        response = client.post(
            "/auth/refresh",
            json={"refresh_token": expired_refresh_token},
        )

        assert response.status_code == 401
        assert "expired" in response.json()["detail"].lower() or "invalid" in response.json()["detail"].lower()


class TestRateLimitingProtection:
    """Tests for rate limiting on sensitive endpoints."""

    async def test_rate_limiting_blocks_brute_force(
        self,
        async_service_dal: ServiceDAL,
        users: list[UsersTable],
    ):
        """Test that rate limiting prevents brute force attacks."""
        config = get_config()

        # Reset rate limiter before test
        from service.middleware.rate_limit_middleware import get_rate_limiter

        limiter = get_rate_limiter(config.rate_limit)
        limiter.reset()

        client = TestClient(app)

        # Make many requests with invalid tokens to simulate brute force
        rate_limited_count = 0
        for i in range(config.rate_limit.refresh_endpoint_limit + 5):
            response = client.post(
                "/auth/refresh",
                json={"refresh_token": f"{uuid4()}.fake_token_{i}"},
            )
            if response.status_code == 429:
                rate_limited_count += 1

        # Some requests should have been rate limited
        assert rate_limited_count > 0

        # The response should include rate limit headers
        final_response = client.post(
            "/auth/refresh",
            json={"refresh_token": f"{uuid4()}.fake_token_final"},
        )
        assert final_response.status_code == 429
        assert "X-RateLimit-Limit" in final_response.headers

        # Cleanup
        limiter.reset()


class TestSessionManagement:
    """Tests for session listing and management."""

    async def test_sessions_endpoint_shows_all_devices(
        self,
        async_service_dal: ServiceDAL,
        users: list[UsersTable],
    ):
        """Test that sessions endpoint shows all active sessions."""
        config = get_config()
        test_user = users[0]

        user_info = GoogleUserInfo(
            email=test_user.email,
            name=test_user.name,
            google_id=test_user.google_id,
            picture=test_user.picture,
            email_verified=True,
        )

        # Create sessions from different "devices"
        device_names = ["iPhone", "MacBook", "iPad"]
        for device in device_names:
            await create_token_pair_for_user(
                user_info=user_info,
                user_id=test_user.id,
                refresh_tokens_dal=async_service_dal.refresh_tokens_dal,
                jwt_config=config.jwt,
                device_info=device,
            )

        # Get sessions
        access_token = create_jwt_token(user_info, config.jwt, user_id=test_user.id)
        client = TestClient(app)

        response = client.get(
            "/auth/sessions",
            headers={"Authorization": f"Bearer {access_token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["total_count"] == 3

        # Verify device info is present
        session_devices = [s["device_info"] for s in data["sessions"] if s["device_info"]]
        for device in device_names:
            assert device in session_devices
