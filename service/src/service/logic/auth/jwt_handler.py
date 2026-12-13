from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
import logfire
from pydantic_extra_types.language_code import LanguageAlpha2

from service.config import ENGLISH_LANGUAGE, JWTConfig
from service.models.auth import GoogleUserInfo, JWTPayload
from service.models.exceptions import NotAuthorizedError


def create_jwt_token(
    user_info: GoogleUserInfo,
    jwt_config: JWTConfig,
    user_id: int,
    preferred_language: LanguageAlpha2 | None = None,
) -> str:
    """
    Create a JWT access token for the user.

    Args:
        user_info: User information from Google OAuth
        jwt_config: JWT configuration
        user_id: Database user ID to include in the token

    Returns:
        Encoded JWT token string
    """
    now = datetime.now(UTC)
    # Use access_token_expiration_minutes for new tokens (shorter-lived)
    expiration = now + timedelta(minutes=jwt_config.access_token_expiration_minutes)

    effective_language = preferred_language or getattr(user_info, "preferred_language", None) or ENGLISH_LANGUAGE

    payload = JWTPayload(
        sub=user_info.email,
        email=user_info.email,
        name=user_info.name,
        google_id=user_info.google_id,
        exp=int(expiration.timestamp()),
        iat=int(now.timestamp()),
        user_id=user_id,
        preferred_language=effective_language,
    )

    # Exclude None values from the payload
    payload_dict = {k: v for k, v in payload.model_dump().items() if v is not None}

    token = jwt.encode(
        payload_dict,
        jwt_config.secret_key,
        algorithm=jwt_config.algorithm,
    )

    return token


def verify_jwt_token(token: str, jwt_config: JWTConfig) -> JWTPayload:
    try:
        payload: dict[str, Any] = jwt.decode(
            token,
            jwt_config.secret_key,
            algorithms=[jwt_config.algorithm],
        )
        return JWTPayload.model_validate(payload)
    except jwt.ExpiredSignatureError as e:
        logfire.error("Token has expired")
        raise NotAuthorizedError from e
    except jwt.DecodeError as e:
        logfire.exception(
            "Malformed token - invalid JWT format",
            extra={"token_length": len(token) if token else 0, "has_dots": token.count(".") if token else 0},
        )
        raise NotAuthorizedError from e
    except jwt.InvalidTokenError as e:
        logfire.exception("Invalid token")
        raise NotAuthorizedError from e
