from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from fastapi import HTTPException, status

from service.config import JWTConfig
from service.models.auth import GoogleUserInfo, JWTPayload


def create_jwt_token(user_info: GoogleUserInfo, jwt_config: JWTConfig) -> str:
    now = datetime.now(UTC)
    expiration = now + timedelta(minutes=jwt_config.expiration_minutes)

    payload = JWTPayload(
        sub=user_info.email,
        email=user_info.email,
        name=user_info.name,
        google_id=user_info.google_id,
        exp=int(expiration.timestamp()),
        iat=int(now.timestamp()),
    )

    token = jwt.encode(
        payload.model_dump(),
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
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired",
            headers={"WWW-Authenticate": "Bearer"},
        ) from e
    except jwt.InvalidTokenError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from e
