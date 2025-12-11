import logfire
from fastapi import Depends, Request, status
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette.middleware.base import BaseHTTPMiddleware

from service.config import get_config
from service.logic.auth import verify_jwt_token
from service.models.auth import PUBLIC_TAG, JWTPayload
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


def _create_unauthorized_response(request: Request, message: str = "Not authorized") -> JSONResponse:
    """Create a 401 response with cleared auth cookies."""
    origin = request.headers.get("Origin", request.headers.get("Referer", "https://"))
    use_secure_cookies = origin.startswith("https://")
    samesite_policy: str = "lax" if use_secure_cookies else "none"

    response = JSONResponse(
        status_code=status.HTTP_401_UNAUTHORIZED,
        content={
            "error": "Unauthorized",
            "message": message,
        },
    )

    # Clear both auth cookies to force re-login
    response.delete_cookie(
        key="access_token",
        httponly=True,
        secure=use_secure_cookies,
        samesite=samesite_policy,
        path="/",
    )
    response.delete_cookie(
        key="refresh_token",
        httponly=True,
        secure=use_secure_cookies,
        samesite=samesite_policy,
        path="/",
    )

    return response


class AuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        route = request.scope.get("route")
        if route and PUBLIC_TAG in getattr(route, "tags", []):
            return await call_next(request)

        try:
            await get_current_user(request)
        except Exception:
            logfire.exception(
                "Auth middleware - authentication error",
                path=request.url.path,
                method=request.method,
            )
            return _create_unauthorized_response(request)

        return await call_next(request)
