from urllib.parse import urlencode

import logfire
from fastapi import APIRouter, Depends, HTTPException, Query, status
from starlette.responses import RedirectResponse

from service.config import ServiceConfig, get_config
from service.db.service_dal import service_dal_depends
from service.logic.auth import create_jwt_token, exchange_code_for_token, get_user_info_from_google
from service.models.auth import GoogleAuthParams, GoogleAuthResponse

GOOGLE_URL = "https://accounts.google.com/o/oauth2/v2/auth"

auth_router = APIRouter(prefix="/auth", tags=["auth"])


@auth_router.get("/login", response_class=RedirectResponse)
async def login(config: ServiceConfig = Depends(get_config)) -> RedirectResponse:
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
    service_dal: service_dal_depends,
    code: str = Query(..., description="Authorization code from Google"),
    config: ServiceConfig = Depends(get_config),
) -> RedirectResponse:
    oauth_config = config.oauth
    jwt_config = config.jwt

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

        await service_dal.users_dal.add_user(user_info)

        # Create our own JWT token for the user
        logfire.info("Creating JWT token for user", extra={"email": user_info.email})
        jwt_token = create_jwt_token(user_info, jwt_config)

        # Redirect to frontend with the token
        frontend_url = oauth_config.frontend_redirect_url
        redirect_url = f"{frontend_url}?token={jwt_token}"

        logfire.info("Redirecting to frontend with token")
        return RedirectResponse(url=redirect_url)

    except HTTPException:
        # Re-raise HTTP exceptions as-is
        raise
    except Exception as e:
        logfire.exception("Unexpected error during OAuth callback")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Authentication failed",
        ) from e
