from typing import Any

import httpx
import jwt
import logfire
from fastapi import HTTPException, status

from service.config import OAuthConfig
from service.models.auth import GoogleAuthCallback, GoogleAuthResponse, GoogleUserInfo

GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"  # noqa: S105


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


def get_user_info_from_google(id_token: str, oauth_config: OAuthConfig) -> GoogleUserInfo:
    try:
        payload: dict[str, Any] = jwt.decode(
            id_token,
            options={"verify_signature": False},
            audience=oauth_config.google_client_id,
        )

        # Verify the token is for our client
        if payload.get("aud") != oauth_config.google_client_id:
            logfire.error(
                "Invalid token audience",
                extra={"audience": payload.get("aud"), "expected": oauth_config.google_client_id},
            )
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        # Verify the issuer is Google
        if payload.get("iss") not in {"https://accounts.google.com", "accounts.google.com"}:
            logfire.error(
                "Invalid token issuer",
                extra={
                    "issuer": payload.get("iss"),
                    "expected": ["https://accounts.google.com", "accounts.google.com"],
                },
            )
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        return GoogleUserInfo(
            email=payload.get("email", ""),
            name=payload.get("name", ""),
            google_id=payload.get("sub", ""),
            picture=payload.get("picture"),
            email_verified=payload.get("email_verified", False),
        )
    except jwt.DecodeError as e:
        logfire.exception("Failed to decode Google ID token")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
        ) from e
    except (KeyError, ValueError) as e:
        logfire.exception("Missing required fields in Google ID token")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
        ) from e
