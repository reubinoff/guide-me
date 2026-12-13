import httpx
import jwt
import logfire
from fastapi import HTTPException, status
from jwt import PyJWKClient

from service.config import OAuthConfig
from service.models.auth import GoogleAuthCallback, GoogleAuthResponse, GoogleUserInfo

GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"  # noqa: S105
GOOGLE_JWKS_URL = "https://www.googleapis.com/oauth2/v3/certs"
GOOGLE_ISSUERS = ("https://accounts.google.com", "accounts.google.com")

# Cache the JWK client to avoid fetching keys on every request
_jwk_client: PyJWKClient | None = None


def _get_jwk_client() -> PyJWKClient:
    global _jwk_client  # noqa: PLW0603
    if _jwk_client is None:
        _jwk_client = PyJWKClient(GOOGLE_JWKS_URL, cache_keys=True, lifespan=3600)
    return _jwk_client


async def exchange_code_for_token(code: str, oauth_config: OAuthConfig) -> GoogleAuthResponse:
    data = GoogleAuthCallback(
        code=code,
        client_id=oauth_config.google_client_id,
        client_secret=oauth_config.google_client_secret,
        redirect_uri=oauth_config.google_redirect_uri,
        grant_type="authorization_code",
    )

    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(GOOGLE_TOKEN_URL, data=data.model_dump())
            response.raise_for_status()
            response_data = response.json()
            return GoogleAuthResponse.model_validate(response_data)
    except httpx.HTTPStatusError as e:
        logfire.exception("Failed to exchange code for token")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to exchange authorization code for token",
        ) from e
    except httpx.RequestError as e:
        logfire.exception("Request error while exchanging code for token")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to connect to Google OAuth service",
        ) from e


def get_user_info_from_google(token: str, oauth_config: OAuthConfig) -> GoogleUserInfo:
    """
    Verify and decode Google ID token with cryptographic signature verification.

    Uses Google's public keys (JWKs) to verify the JWT signature, ensuring the token
    was actually issued by Google and hasn't been tampered with.
    """
    try:
        # Get the signing key from Google's JWKs
        jwk_client = _get_jwk_client()
        signing_key = jwk_client.get_signing_key_from_jwt(token)

        # Verify and decode the token
        # This validates: signature, audience, issuer, and expiration
        payload = jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256"],
            audience=oauth_config.google_client_id,
            issuer=GOOGLE_ISSUERS,
            options={"require": ["exp", "iat", "iss", "aud", "sub"]},
        )

        return GoogleUserInfo(
            email=payload.get("email", ""),
            name=payload.get("name", ""),
            google_id=payload.get("sub", ""),
            picture=payload.get("picture"),
            email_verified=payload.get("email_verified", False),
        )
    except jwt.ExpiredSignatureError as e:
        logfire.exception("Google ID token has expired")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Google ID token has expired",
        ) from e
    except jwt.InvalidAudienceError as e:
        logfire.exception("Invalid audience in Google ID token")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Google ID token",
        ) from e
    except jwt.InvalidIssuerError as e:
        logfire.exception("Invalid issuer in Google ID token")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Google ID token",
        ) from e
    except jwt.PyJWKClientError as e:
        logfire.exception("Failed to fetch Google's public keys")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to verify Google ID token",
        ) from e
    except jwt.InvalidTokenError as e:
        # Catch-all for other JWT validation errors (invalid signature, malformed token, etc.)
        logfire.exception("Invalid Google ID token")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Google ID token",
        ) from e
