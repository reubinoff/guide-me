"""
Tests for Google OAuth ID token verification.

Tests cover:
- Signature verification using Google's public keys (via PyJWT)
- Token validation (audience, issuer, expiration)
- Error handling for invalid/forged tokens
"""

from unittest.mock import MagicMock, patch

import jwt
import pytest
from fastapi import HTTPException

from service.config import OAuthConfig
from service.logic.auth.google_oauth import get_user_info_from_google


@pytest.fixture
def oauth_config() -> OAuthConfig:
    """Create a test OAuth config."""
    return OAuthConfig(
        google_client_id="test-client-id.apps.googleusercontent.com",
        google_client_secret="test-secret",
        google_redirect_uri="http://localhost:8000/auth/google/cb",
        frontend_redirect_url="http://localhost:5173/callback",
    )


@pytest.fixture
def mock_jwk_client():
    """Create a mock JWK client."""
    with patch("service.logic.auth.google_oauth._get_jwk_client") as mock_get_client:
        mock_client = MagicMock()
        mock_signing_key = MagicMock()
        mock_signing_key.key = "mock_key"
        mock_client.get_signing_key_from_jwt.return_value = mock_signing_key
        mock_get_client.return_value = mock_client
        yield mock_client


class TestGoogleIdTokenVerification:
    """Tests for Google ID token signature verification."""

    def test_valid_token_extracts_user_info(self, oauth_config: OAuthConfig, mock_jwk_client: MagicMock):
        """Test that a valid token correctly extracts user info."""
        mock_payload = {
            "iss": "https://accounts.google.com",
            "sub": "123456789",
            "aud": oauth_config.google_client_id,
            "email": "test@example.com",
            "email_verified": True,
            "name": "Test User",
            "picture": "https://example.com/photo.jpg",
            "exp": 9999999999,
            "iat": 1000000000,
        }

        with patch("service.logic.auth.google_oauth.jwt.decode") as mock_decode:
            mock_decode.return_value = mock_payload

            user_info = get_user_info_from_google("valid_token", oauth_config)

            # Verify jwt.decode was called with correct parameters
            mock_decode.assert_called_once()
            call_args = mock_decode.call_args
            assert call_args[0][0] == "valid_token"
            assert call_args[1]["audience"] == oauth_config.google_client_id
            assert call_args[1]["algorithms"] == ["RS256"]

            # Verify extracted user info
            assert user_info.email == "test@example.com"
            assert user_info.name == "Test User"
            assert user_info.google_id == "123456789"
            assert user_info.picture == "https://example.com/photo.jpg"
            assert user_info.email_verified is True

    def test_forged_token_with_invalid_signature_rejected(self, oauth_config: OAuthConfig, mock_jwk_client: MagicMock):
        """
        Test that a forged token with an invalid signature is rejected.

        This is the critical security fix - previously tokens were decoded
        without signature verification, allowing attackers to forge tokens.
        """
        with patch("service.logic.auth.google_oauth.jwt.decode") as mock_decode:
            # Simulate signature verification failure
            mock_decode.side_effect = jwt.InvalidSignatureError("Invalid signature")

            with pytest.raises(HTTPException) as exc_info:
                get_user_info_from_google("forged_token_with_fake_signature", oauth_config)

            assert exc_info.value.status_code == 401
            assert "Invalid" in exc_info.value.detail

    def test_token_with_wrong_audience_rejected(self, oauth_config: OAuthConfig, mock_jwk_client: MagicMock):
        """
        Test that a token with wrong audience (aud claim) is rejected.

        The audience must match our client ID to prevent tokens issued
        for other applications from being accepted.
        """
        with patch("service.logic.auth.google_oauth.jwt.decode") as mock_decode:
            mock_decode.side_effect = jwt.InvalidAudienceError("Token has wrong audience")

            with pytest.raises(HTTPException) as exc_info:
                get_user_info_from_google("token_for_different_app", oauth_config)

            assert exc_info.value.status_code == 401

    def test_token_with_wrong_issuer_rejected(self, oauth_config: OAuthConfig, mock_jwk_client: MagicMock):
        """
        Test that a token with wrong issuer (iss claim) is rejected.

        The issuer must be accounts.google.com to ensure the token
        was actually issued by Google.
        """
        with patch("service.logic.auth.google_oauth.jwt.decode") as mock_decode:
            mock_decode.side_effect = jwt.InvalidIssuerError("Wrong issuer")

            with pytest.raises(HTTPException) as exc_info:
                get_user_info_from_google("token_with_fake_issuer", oauth_config)

            assert exc_info.value.status_code == 401

    def test_expired_token_rejected(self, oauth_config: OAuthConfig, mock_jwk_client: MagicMock):
        """
        Test that an expired token is rejected.

        PyJWT checks the exp claim and rejects expired tokens.
        """
        with patch("service.logic.auth.google_oauth.jwt.decode") as mock_decode:
            mock_decode.side_effect = jwt.ExpiredSignatureError("Token expired")

            with pytest.raises(HTTPException) as exc_info:
                get_user_info_from_google("expired_token", oauth_config)

            assert exc_info.value.status_code == 401
            assert "expired" in exc_info.value.detail.lower()

    def test_malformed_token_rejected(self, oauth_config: OAuthConfig, mock_jwk_client: MagicMock):
        """
        Test that a malformed/corrupted token is rejected.
        """
        with patch("service.logic.auth.google_oauth.jwt.decode") as mock_decode:
            mock_decode.side_effect = jwt.DecodeError("Invalid token format")

            with pytest.raises(HTTPException) as exc_info:
                get_user_info_from_google("not_a_valid_jwt", oauth_config)

            assert exc_info.value.status_code == 401

    def test_token_without_email_returns_empty_email(self, oauth_config: OAuthConfig, mock_jwk_client: MagicMock):
        """
        Test that a token without email claim returns empty string for email.
        """
        mock_payload = {
            "iss": "https://accounts.google.com",
            "sub": "123456789",
            "aud": oauth_config.google_client_id,
            # No email in payload
            "name": "Test User",
            "exp": 9999999999,
            "iat": 1000000000,
        }

        with patch("service.logic.auth.google_oauth.jwt.decode") as mock_decode:
            mock_decode.return_value = mock_payload

            user_info = get_user_info_from_google("valid_token", oauth_config)

            assert user_info.email == ""
            assert user_info.email_verified is False

    def test_token_without_picture_returns_none(self, oauth_config: OAuthConfig, mock_jwk_client: MagicMock):
        """
        Test that a token without picture claim returns None.
        """
        mock_payload = {
            "iss": "https://accounts.google.com",
            "sub": "123456789",
            "aud": oauth_config.google_client_id,
            "email": "test@example.com",
            "email_verified": True,
            "name": "Test User",
            # No picture in payload
            "exp": 9999999999,
            "iat": 1000000000,
        }

        with patch("service.logic.auth.google_oauth.jwt.decode") as mock_decode:
            mock_decode.return_value = mock_payload

            user_info = get_user_info_from_google("valid_token", oauth_config)

            assert user_info.picture is None

    def test_jwk_client_error_returns_503(self, oauth_config: OAuthConfig):
        """
        Test that JWK client errors (network issues) return 503.
        """
        with patch("service.logic.auth.google_oauth._get_jwk_client") as mock_get_client:
            mock_client = MagicMock()
            mock_client.get_signing_key_from_jwt.side_effect = jwt.PyJWKClientError("Failed to fetch keys")
            mock_get_client.return_value = mock_client

            with pytest.raises(HTTPException) as exc_info:
                get_user_info_from_google("valid_token", oauth_config)

            assert exc_info.value.status_code == 503
            assert "verify" in exc_info.value.detail.lower()


class TestSecurityScenarios:
    """
    Security-focused tests that verify the fix for the authentication bypass vulnerability.

    These tests simulate attack scenarios that would have succeeded before the fix.
    """

    def test_attacker_cannot_forge_token_for_victim(self, oauth_config: OAuthConfig, mock_jwk_client: MagicMock):
        """
        Test Scenario: Attacker tries to impersonate a victim by creating a forged JWT.

        Attack flow (that should be blocked):
        1. Attacker creates JWT with claims: {"aud": "CLIENT_ID", "iss": "accounts.google.com",
           "sub": "victim_google_id", "email": "victim@gmail.com"}
        2. Attacker signs it with their own key
        3. Server should REJECT this because signature verification will fail
        """
        with patch("service.logic.auth.google_oauth.jwt.decode") as mock_decode:
            # The real PyJWT will reject this because the signature
            # doesn't match Google's public keys
            mock_decode.side_effect = jwt.InvalidSignatureError("Could not verify token signature")

            with pytest.raises(HTTPException) as exc_info:
                get_user_info_from_google("forged_victim_impersonation_token", oauth_config)

            assert exc_info.value.status_code == 401

    def test_attacker_cannot_use_token_from_different_app(self, oauth_config: OAuthConfig, mock_jwk_client: MagicMock):
        """
        Test Scenario: Attacker obtains a valid Google token issued for a different
        application and tries to use it here.

        The token might have a valid Google signature, but the audience (aud) claim
        won't match our client ID.
        """
        with patch("service.logic.auth.google_oauth.jwt.decode") as mock_decode:
            mock_decode.side_effect = jwt.InvalidAudienceError(
                f"Token has wrong audience 'other-app.apps.googleusercontent.com', "
                f"expected '{oauth_config.google_client_id}'"
            )

            with pytest.raises(HTTPException) as exc_info:
                get_user_info_from_google("token_for_different_app", oauth_config)

            assert exc_info.value.status_code == 401

    def test_attacker_cannot_replay_expired_token(self, oauth_config: OAuthConfig, mock_jwk_client: MagicMock):
        """
        Test Scenario: Attacker captures a valid token and tries to replay it
        after it has expired.
        """
        with patch("service.logic.auth.google_oauth.jwt.decode") as mock_decode:
            mock_decode.side_effect = jwt.ExpiredSignatureError("Token has expired")

            with pytest.raises(HTTPException) as exc_info:
                get_user_info_from_google("captured_but_now_expired_token", oauth_config)

            assert exc_info.value.status_code == 401
