"""
Tests for authentication endpoints and OAuth flow.

All HTTP calls to Google OAuth APIs are mocked.
"""

import httpx
import pytest
from fastapi.testclient import TestClient

from service.main import app
from service.models.auth import GoogleAuthResponse, GoogleUserInfo

client = TestClient(app)


def create_mock_google_id_token() -> str:
    """Create a mock Google ID token for testing."""
    import base64
    import json

    payload = {
        "iss": "https://accounts.google.com",
        "sub": "123456789",
        "aud": "test-client-id.apps.googleusercontent.com",
        "email": "test@example.com",
        "email_verified": True,
        "name": "Test User",
        "picture": "https://example.com/photo.jpg",
    }
    header = base64.urlsafe_b64encode(json.dumps({"alg": "RS256", "typ": "JWT"}).encode()).decode().rstrip("=")
    body = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip("=")
    signature = base64.urlsafe_b64encode(b"fake_signature").decode().rstrip("=")
    return f"{header}.{body}.{signature}"


@pytest.mark.asyncio
async def test_login_redirects_to_google():
    """Test that /auth/login redirects to Google OAuth consent screen."""
    response = client.get("/auth/login", follow_redirects=False)

    assert response.status_code == 307  # Temporary redirect
    assert "location" in response.headers

    redirect_url = response.headers["location"]
    assert "accounts.google.com/o/oauth2/v2/auth" in redirect_url
    assert "client_id=" in redirect_url
    assert "redirect_uri=" in redirect_url
    assert "response_type=code" in redirect_url
    assert "scope=openid" in redirect_url
    assert "scope=" in redirect_url and "email" in redirect_url
    assert "scope=" in redirect_url and "profile" in redirect_url


async def test_callback_successful_oauth_flow(monkeypatch):
    """Test successful OAuth callback flow with mocked Google functions."""
    mock_id_token = create_mock_google_id_token()

    # Mock the exchange_code_for_token function
    async def mock_exchange_code(code: str, oauth_config):
        return GoogleAuthResponse(
            access_token="mock_access_token",
            expires_in=3600,
            token_type="Bearer",
            scope="openid email profile",
            id_token=mock_id_token,
            refresh_token="mock_refresh_token",
        )

    # Mock the get_user_info_from_google function
    def mock_get_user_info(token: str, oauth_config):
        return GoogleUserInfo(
            email="test@example.com",
            name="Test User",
            google_id="123456789",
            picture="https://example.com/photo.jpg",
            email_verified=True,
        )

    # Patch in the router module where they're imported
    monkeypatch.setattr("service.routers.auth.exchange_code_for_token", mock_exchange_code)
    monkeypatch.setattr("service.routers.auth.get_user_info_from_google", mock_get_user_info)

    # Test the callback endpoint
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/auth/google/cb?code=mock_authorization_code", follow_redirects=False)

        assert response.status_code == 307  # Redirect to frontend
        assert "location" in response.headers

        redirect_url = response.headers["location"]
        assert "http://localhost:5173" in redirect_url  # Frontend URL

        # Tokens should NOT be in URL (security fix)
        assert "access_token=" not in redirect_url
        assert "refresh_token=" not in redirect_url

        # Tokens should be in HTTP-only cookies
        assert "access_token" in response.cookies
        assert "refresh_token" in response.cookies
        assert len(response.cookies["access_token"]) > 0
        assert len(response.cookies["refresh_token"]) > 0


@pytest.mark.asyncio
async def test_jwt_token_creation_and_verification():
    """Test creating and verifying JWT tokens."""
    from service.config import get_config
    from service.logic.auth import create_jwt_token, verify_jwt_token
    from service.models.auth import GoogleUserInfo

    config = get_config()

    # Create a user info object
    user_info = GoogleUserInfo(
        email="test@example.com",
        name="Test User",
        google_id="123456789",
        picture="https://example.com/photo.jpg",
        email_verified=True,
    )

    # Create JWT token
    token = create_jwt_token(user_info, config.jwt, user_id=0)
    assert isinstance(token, str)
    assert len(token) > 0

    # Verify the token
    payload = verify_jwt_token(token, config.jwt)
    assert payload.email == "test@example.com"
    assert payload.name == "Test User"
    assert payload.google_id == "123456789"
    assert payload.sub == "test@example.com"


@pytest.mark.asyncio
async def test_protected_endpoint_requires_authentication():
    """Test that protected endpoints return 403 without auth token."""
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as ac:
        # Try to access protected endpoint without auth header
        response = await ac.get("/location/street?latitude=48.2&longitude=16.4")

        assert response.status_code == 401  # Unauthorized when no authentication
        assert "Unauthorized" in response.json()["error"]


@pytest.mark.asyncio
async def test_protected_endpoint_works_with_valid_token(mock_aiohttp):
    """Test that protected endpoints work with valid authentication token."""
    from service.config import get_config
    from service.logic.auth import create_jwt_token
    from service.models.auth import GoogleUserInfo

    config = get_config()

    # Create a valid token
    user_info = GoogleUserInfo(
        email="test@example.com",
        name="Test User",
        google_id="123456789",
        email_verified=True,
    )
    token = create_jwt_token(user_info, config.jwt, user_id=0)

    # Use the token to access protected endpoint
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as ac:
        headers = {"Authorization": f"Bearer {token}"}
        response = await ac.get("/location/street?latitude=48.2&longitude=16.4", headers=headers)

        assert response.status_code == 200
        data = response.json()
        assert "coordinates" in data


@pytest.mark.asyncio
async def test_protected_endpoint_rejects_invalid_token():
    """Test that protected endpoints reject invalid tokens and clears access_token cookie.

    Note: Only the access_token cookie is cleared, NOT the refresh_token cookie.
    The refresh_token is preserved so the client can use it to get a new access_token
    via the /auth/refresh endpoint. This enables seamless token refresh for returning users.
    """
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as ac:
        headers = {"Authorization": "Bearer invalid_token_here"}
        response = await ac.get("/location/street?latitude=48.2&longitude=16.4", headers=headers)

        assert response.status_code == 401  # Unauthorized
        assert "message" in response.json()

        # Verify only access_token cookie is cleared (preserve refresh_token for token refresh flow)
        set_cookie_headers = response.headers.get_list("set-cookie")
        assert any("access_token" in cookie for cookie in set_cookie_headers)
        # refresh_token should NOT be cleared - it may still be valid for token refresh
        assert not any("refresh_token" in cookie for cookie in set_cookie_headers)


@pytest.mark.asyncio
async def test_callback_missing_code_parameter():
    """Test that callback endpoint redirects to login when code parameter is missing."""
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as ac:
        # Call without code parameter
        response = await ac.get("/auth/google/cb", follow_redirects=False)

        # Should redirect to login page instead of returning an error
        assert response.status_code == 307  # Temporary Redirect
        assert "location" in response.headers
        assert "/login" in response.headers["location"]


@pytest.mark.asyncio
async def test_get_user_info_endpoint():
    """Test that /users/get-user-info returns user information."""
    from service.config import get_config
    from service.logic.auth import create_jwt_token
    from service.models.auth import GoogleUserInfo

    config = get_config()

    # Create a valid token and user
    user_info = GoogleUserInfo(
        email="test_user_info@example.com",
        name="Test User Info",
        google_id="987654321",
        picture="https://example.com/avatar.jpg",
        email_verified=True,
    )
    token = create_jwt_token(user_info, config.jwt, user_id=0)

    # First, create the user by simulating the OAuth callback
    mock_id_token = create_mock_google_id_token()

    async def mock_exchange_code(code: str, oauth_config):
        return GoogleAuthResponse(
            access_token="mock_access_token",
            expires_in=3600,
            token_type="Bearer",
            scope="openid email profile",
            id_token=mock_id_token,
            refresh_token="mock_refresh_token",
        )

    def mock_get_user_info(id_token: str, oauth_config):
        return GoogleUserInfo(
            email="test_user_info@example.com",
            name="Test User Info",
            google_id="987654321",
            picture="https://example.com/avatar.jpg",
            email_verified=True,
        )

    import service.routers.auth

    original_exchange = service.routers.auth.exchange_code_for_token
    original_get_info = service.routers.auth.get_user_info_from_google

    service.routers.auth.exchange_code_for_token = mock_exchange_code
    service.routers.auth.get_user_info_from_google = mock_get_user_info

    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as ac:
            # Create user via callback
            await ac.get("/auth/google/cb?code=mock_code", follow_redirects=False)

            # Now test the get-user-info endpoint
            headers = {"Authorization": f"Bearer {token}"}
            response = await ac.get("/users/get-user-info", headers=headers)

            assert response.status_code == 200
            data = response.json()
            assert data["email"] == "test_user_info@example.com"
            assert data["name"] == "Test User Info"
            assert data["google_id"] == "987654321"
            assert data["picture"] == "https://example.com/avatar.jpg"
    finally:
        service.routers.auth.exchange_code_for_token = original_exchange
        service.routers.auth.get_user_info_from_google = original_get_info


@pytest.mark.asyncio
async def test_get_user_info_requires_authentication():
    """Test that /users/get-user-info requires authentication."""
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as ac:
        # Try without auth header
        response = await ac.get("/users/get-user-info")
        assert response.status_code == 401  # Unauthorized when no authentication
