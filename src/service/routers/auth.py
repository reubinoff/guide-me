from urllib.parse import urlencode

import logfire
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import JSONResponse
from starlette.responses import RedirectResponse

from service.config import ServiceConfig, get_config
from service.db.service_dal import service_dal_depends
from service.logic.auth import (
    TokenExpiredError,
    TokenNotFoundError,
    TokenTheftDetectedError,
    create_token_pair_for_user,
    exchange_code_for_token,
    find_token_by_value,
    get_user_info_from_google,
    revoke_token_family,
    revoke_user_tokens,
    verify_and_rotate_refresh_token,
)
from service.middleware.auth_middleware import get_current_user
from service.middleware.rate_limit_middleware import check_refresh_rate_limit
from service.models.auth import (
    ActiveSessionsResponse,
    GoogleAuthParams,
    GoogleAuthResponse,
    JWTPayload,
    LogoutRequest,
    RefreshTokenMetadata,
    RefreshTokenRequest,
    TokenPair,
)

GOOGLE_URL = "https://accounts.google.com/o/oauth2/v2/auth"
COOKIE_AUTH_PLACEHOLDER = "cookie-auth"

auth_router = APIRouter(prefix="/auth", tags=["auth"])


@auth_router.get("/login", response_class=RedirectResponse)
async def login(config: ServiceConfig = Depends(get_config)) -> RedirectResponse:
    """Initiate Google OAuth login flow."""
    oauth_config = config.oauth

    google_auth_params = GoogleAuthParams(
        client_id=oauth_config.google_client_id,
        redirect_uri=oauth_config.google_redirect_uri,
        response_type="code",
        scope="openid email profile",
        access_type="offline",
    )

    google_auth_url = f"{GOOGLE_URL}?{urlencode(google_auth_params.model_dump())}"

    logfire.info("Redirecting user to Google OAuth consent screen")
    return RedirectResponse(url=google_auth_url)


@auth_router.get("/google/cb", description="Callback endpoint for OAuth2", response_class=RedirectResponse)
async def google_callback(
    request: Request,
    service_dal: service_dal_depends,
    code: str | None = Query(None, description="Authorization code from Google"),
    error: str | None = Query(None, description="Error from Google OAuth"),
    config: ServiceConfig = Depends(get_config),
) -> RedirectResponse:
    """Handle Google OAuth callback and issue token pair."""
    oauth_config = config.oauth
    jwt_config = config.jwt

    # Handle missing code - redirect to login page
    # This can happen if:
    # - User bookmarked the callback URL and accessed it directly
    # - Browser reloaded the callback page after OAuth completed
    # - Google OAuth flow failed or was cancelled
    if not code:
        logfire.warn(
            "OAuth callback accessed without code",
            extra={"error": error, "has_code": code is not None},
        )
        # Redirect to frontend login page
        frontend_base = oauth_config.frontend_redirect_url.rsplit("/", 1)[0]
        return RedirectResponse(url=f"{frontend_base}/login")

    try:
        logfire.info("Exchanging authorization code for tokens")
        token_data: GoogleAuthResponse = await exchange_code_for_token(code, oauth_config)

        # Extract the ID token from the response
        id_token = token_data.id_token
        if not id_token:
            logfire.error("No ID token in Google response")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No ID token received from Google",
            )

        # Get user info from the ID token
        logfire.info("Extracting user info from ID token")
        user_info = get_user_info_from_google(id_token, oauth_config)

        # Add or update user in database
        user = await service_dal.users_dal.add_user(user_info)

        # Get device info from User-Agent header
        device_info = request.headers.get("User-Agent", "Unknown")

        # Create token pair (access + refresh)
        logfire.info("Creating token pair for user", extra={"email": user_info.email})
        token_pair = await create_token_pair_for_user(
            user_info=user_info,
            user_id=user.id,
            refresh_tokens_dal=service_dal.refresh_tokens_dal,
            jwt_config=jwt_config,
            device_info=device_info,
        )

        # Redirect to frontend with tokens set as HTTP-only cookies
        # This is more secure than URL parameters which can leak via:
        # - Browser history
        # - Server logs
        # - Referer headers
        frontend_url = oauth_config.frontend_redirect_url

        # Determine cookie settings based on environment
        # In production (HTTPS), use secure cookies with SameSite=lax
        # In development (HTTP localhost), use SameSite=none for cross-origin
        use_secure_cookies = frontend_url.startswith("https://")
        # SameSite=none is needed for cross-origin cookies in development
        # (frontend on different port than backend)
        samesite_policy: str = "lax" if use_secure_cookies else "none"

        response = RedirectResponse(url=frontend_url)

        # Set access token as HTTP-only cookie
        response.set_cookie(
            key="access_token",
            value=token_pair.access_token,
            httponly=True,
            secure=use_secure_cookies,
            samesite=samesite_policy,
            max_age=token_pair.expires_in,
            path="/",
        )

        # Set refresh token as HTTP-only cookie with longer expiry
        response.set_cookie(
            key="refresh_token",
            value=token_pair.refresh_token,
            httponly=True,
            secure=use_secure_cookies,
            samesite=samesite_policy,
            max_age=jwt_config.refresh_token_expiration_days * 24 * 3600,
            path="/",
        )

        logfire.info("Redirecting to frontend with tokens in secure cookies")
        return response

    except HTTPException:
        # Re-raise HTTP exceptions as-is
        raise
    except Exception as e:
        logfire.exception("Unexpected error during OAuth callback")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Authentication failed",
        ) from e


@auth_router.post("/refresh", response_model=TokenPair)
async def refresh_tokens(
    request: Request,
    body: RefreshTokenRequest,
    service_dal: service_dal_depends,
    config: ServiceConfig = Depends(get_config),
) -> JSONResponse:
    """
    Refresh access token using a valid refresh token.

    This endpoint implements token rotation - the old refresh token is
    invalidated and a new one is issued.

    Returns new tokens both in HTTP-only cookies (for browser security)
    and in the JSON body (for API clients).

    Rate limited to prevent brute force attacks.
    """
    # Apply rate limiting
    await check_refresh_rate_limit(request, config.rate_limit)

    # Get device info for the new token
    device_info = request.headers.get("User-Agent", "Unknown")

    # Get refresh token from body or fallback to cookie
    refresh_token = body.refresh_token
    if not refresh_token or refresh_token == COOKIE_AUTH_PLACEHOLDER:
        refresh_token = request.cookies.get("refresh_token", "")

    try:
        token_pair = await verify_and_rotate_refresh_token(
            token=refresh_token,
            refresh_tokens_dal=service_dal.refresh_tokens_dal,
            users_dal=service_dal.users_dal,
            jwt_config=config.jwt,
            device_info=device_info,
        )

        logfire.info("Token refreshed successfully")

        # Determine cookie settings based on request origin
        origin = request.headers.get("Origin", request.headers.get("Referer", "https://"))
        use_secure_cookies = origin.startswith("https://")
        samesite_policy: str = "lax" if use_secure_cookies else "none"

        # Create response with token pair in JSON body
        response = JSONResponse(content=token_pair.model_dump())

        # Set access token as HTTP-only cookie
        response.set_cookie(
            key="access_token",
            value=token_pair.access_token,
            httponly=True,
            secure=use_secure_cookies,
            samesite=samesite_policy,
            max_age=token_pair.expires_in,
            path="/",
        )

        # Set refresh token as HTTP-only cookie with longer expiry
        response.set_cookie(
            key="refresh_token",
            value=token_pair.refresh_token,
            httponly=True,
            secure=use_secure_cookies,
            samesite=samesite_policy,
            max_age=config.jwt.refresh_token_expiration_days * 24 * 3600,
            path="/",
        )

        return response

    except TokenTheftDetectedError as e:
        logfire.error("SECURITY: Token theft detected during refresh")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Security alert: Your session has been compromised. Please login again.",
        ) from e
    except TokenExpiredError as e:
        logfire.info("Refresh token expired")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has expired. Please login again.",
        ) from e
    except TokenNotFoundError as e:
        logfire.info("Invalid refresh token")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token. Please login again.",
        ) from e


@auth_router.post("/logout")
async def logout(
    request: Request,
    body: LogoutRequest,
    service_dal: service_dal_depends,
    current_user: JWTPayload = Depends(get_current_user),
) -> JSONResponse:
    """
    Logout user by revoking their refresh tokens.

    If all_devices=true, revokes all refresh tokens for the user.
    Otherwise, revokes only the current device's token family.

    Also clears the HTTP-only auth cookies.
    """
    if current_user.user_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User ID not found in token",
        )

    reason = "logout_all" if body.all_devices else "user_logout"

    # Get refresh token from body or fallback to cookie
    refresh_token = body.refresh_token
    if not refresh_token or refresh_token == COOKIE_AUTH_PLACEHOLDER:
        refresh_token = request.cookies.get("refresh_token", "")

    try:
        # Parse the token to get the family if we're not revoking all
        if body.all_devices:
            # Revoke all user tokens
            count = await revoke_user_tokens(
                user_id=current_user.user_id,
                reason=reason,
                refresh_tokens_dal=service_dal.refresh_tokens_dal,
            )
            logfire.info("User logged out from all devices", extra={"count": count})
            message = f"Logged out from {count} device(s)"
        else:
            # Revoke only the current device's token family
            # Find the token to identify the family
            token_record = await find_token_by_value(
                refresh_token,
                service_dal.refresh_tokens_dal,
            )

            if token_record:
                # Revoke the family of this token
                count = await revoke_token_family(
                    family_id=token_record.token_family,
                    reason=reason,
                    refresh_tokens_dal=service_dal.refresh_tokens_dal,
                )
            else:
                # Token not found or invalid - just log and return success
                # (Client might have sent an old/invalid token, but they want to logout anyway)
                logfire.warn("Logout requested with invalid/not-found token")
                count = 0

            logfire.info("User logged out", extra={"count": count})
            message = "Logged out successfully"

        # Create response and clear auth cookies
        response = JSONResponse(content={"message": message})

        # Determine cookie settings based on request origin
        origin = request.headers.get("Origin", request.headers.get("Referer", "https://"))
        use_secure_cookies = origin.startswith("https://")
        samesite_policy: str = "lax" if use_secure_cookies else "none"

        # Clear access token cookie
        response.delete_cookie(
            key="access_token",
            httponly=True,
            secure=use_secure_cookies,
            samesite=samesite_policy,
            path="/",
        )

        # Clear refresh token cookie
        response.delete_cookie(
            key="refresh_token",
            httponly=True,
            secure=use_secure_cookies,
            samesite=samesite_policy,
            path="/",
        )

        return response

    except Exception as e:
        logfire.exception("Error during logout")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Logout failed",
        ) from e


@auth_router.get("/sessions", response_model=ActiveSessionsResponse)
async def get_sessions(
    service_dal: service_dal_depends,
    current_user: JWTPayload = Depends(get_current_user),
) -> ActiveSessionsResponse:
    """
    Get all active sessions (refresh tokens) for the current user.

    Returns a list of active sessions with device info and last used time.
    """
    if current_user.user_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User ID not found in token",
        )

    active_tokens = await service_dal.refresh_tokens_dal.get_user_active_tokens(current_user.user_id)

    sessions = [
        RefreshTokenMetadata(
            token_id=token.id,
            device_info=token.device_info,
            created_at=token.created_at,
            last_used_at=token.last_used_at,
            is_current=False,  # We don't track current session ID in this implementation
        )
        for token in active_tokens
        if token.created_at is not None
    ]

    return ActiveSessionsResponse(
        sessions=sessions,
        total_count=len(sessions),
    )
