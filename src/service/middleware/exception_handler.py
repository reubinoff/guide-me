import logfire
from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from jwt import InvalidTokenError
from pydantic import ValidationError

from service.models.exceptions import BaseAuthError, GoogleMapsAPIError, NotAuthorizedError


def setup_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        logfire.error(
            "Validation error",
            path=request.url.path,
            method=request.method,
            errors=exc.errors(),
        )
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "error": "Validation Error",
                "message": "Invalid request parameters",
                "details": exc.errors(),
            },
        )

    @app.exception_handler(ValidationError)
    async def pydantic_validation_exception_handler(request: Request, exc: ValidationError) -> JSONResponse:
        logfire.error(
            "Pydantic validation error",
            path=request.url.path,
            method=request.method,
            errors=exc.errors(),
        )
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "error": "Validation Error",
                "message": "Invalid data format",
                "details": exc.errors(),
            },
        )

    @app.exception_handler(GoogleMapsAPIError)
    async def google_maps_exception_handler(request: Request, exc: GoogleMapsAPIError) -> JSONResponse:
        logfire.error(
            "Google Maps API error",
            path=request.url.path,
            method=request.method,
            error=str(exc),
            status_code=exc.status_code,
        )
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": "Google Maps API Error",
                "message": exc.message,
            },
        )

    async def invalid_token_exception_handler(
        request: Request, exc: BaseAuthError | NotAuthorizedError | InvalidTokenError
    ) -> JSONResponse:
        """Handle invalid/corrupted tokens by clearing auth cookies."""
        logfire.warn(
            "Invalid token - clearing auth cookies",
            path=request.url.path,
            method=request.method,
        )

        # Determine cookie settings based on request origin
        origin = request.headers.get("Origin", request.headers.get("Referer", "https://"))
        use_secure_cookies = origin.startswith("https://")
        samesite_policy: str = "lax" if use_secure_cookies else "none"

        response = JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={
                "error": "Unauthorized",
                "message": str(exc),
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

    @app.exception_handler(BaseAuthError)
    async def base_auth_error_exception_handler(request: Request, exc: BaseAuthError) -> JSONResponse:
        return await invalid_token_exception_handler(request, exc)

    @app.exception_handler(NotAuthorizedError)
    async def not_authorized_error_exception_handler(request: Request, exc: NotAuthorizedError) -> JSONResponse:
        return await invalid_token_exception_handler(request, exc)

    @app.exception_handler(InvalidTokenError)
    async def invalid_token_error_exception_handler(request: Request, exc: InvalidTokenError) -> JSONResponse:
        return await invalid_token_exception_handler(request, exc)

    @app.exception_handler(ValueError)
    async def value_error_exception_handler(request: Request, exc: ValueError) -> JSONResponse:
        logfire.error(
            "Value error",
            path=request.url.path,
            method=request.method,
            error=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={
                "error": "Bad Request",
                "message": str(exc),
            },
        )

    @app.exception_handler(Exception)
    async def generic_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logfire.exception(
            "Unhandled exception",
            path=request.url.path,
            method=request.method,
            error=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "error": "Internal Server Error",
                "message": "An unexpected error occurred. Please try again later.",
            },
        )

    logfire.info("Exception handlers registered")
