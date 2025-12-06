import logfire
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from service.config import ServiceConfig, get_config
from service.logic.auth import verify_jwt_token
from service.models.auth import JWTPayload

# HTTPBearer security scheme for extracting Bearer tokens
security = HTTPBearer()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    config: ServiceConfig = Depends(get_config),
) -> JWTPayload:
    token = credentials.credentials

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Verify and decode the JWT token
    jwt_payload = verify_jwt_token(token, config.jwt)

    logfire.info("JWT token verified", extra={"email": jwt_payload.email})
    return jwt_payload
