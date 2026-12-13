import logfire
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from service.config import get_config
from service.logic.auth import verify_jwt_token
from service.models.auth import JWTPayload
from service.models.exceptions import NotAuthorizedError

# HTTPBearer security scheme for extracting Bearer tokens
# Set auto_error=False to allow checking cookies when header is missing
security = HTTPBearer(auto_error=False)


async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
) -> JWTPayload:
    token = None

    # 1. Try to get token from Authorization header
    if credentials and hasattr(credentials, "credentials"):
        token = credentials.credentials

    # 2. If no header, try to get from HTTP-only cookie
    if not token:
        token = request.cookies.get("access_token")

    if not token:
        raise NotAuthorizedError

    jwt_payload = verify_jwt_token(token, get_config().jwt)

    logfire.info("JWT token verified", extra={"email": jwt_payload.email})
    return jwt_payload
