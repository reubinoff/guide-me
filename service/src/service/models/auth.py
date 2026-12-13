from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field
from pydantic_extra_types.language_code import LanguageAlpha2

PUBLIC_TAG = "not-authenticated"


class GoogleAuthParams(BaseModel):
    client_id: str = Field(..., description="Google OAuth2 Client ID")
    redirect_uri: str = Field(..., description="Google OAuth2 Redirect URI")
    response_type: str = Field(..., description="Google OAuth2 Response Type")
    scope: str = Field(..., description="Google OAuth2 Scope")
    access_type: str = Field(..., description="Google OAuth2 Access Type")


class GoogleAuthResponse(BaseModel):
    access_token: str = Field(..., description="Google OAuth2 Access Token")
    id_token: str = Field(..., description="Google OAuth2 ID Token")
    refresh_token: str | None = Field(None, description="Google OAuth2 Refresh Token")
    expires_in: int = Field(..., description="Google OAuth2 Expires In")
    scope: str = Field(..., description="Google OAuth2 Scope")
    token_type: str = Field(..., description="Google OAuth2 Token Type")


class GoogleAuthCallback(BaseModel):
    code: str = Field(..., description="Google OAuth2 Authorization Code")
    redirect_uri: str = Field(..., description="Google OAuth2 Redirect URI")
    client_id: str = Field(..., description="Google OAuth2 Client ID")
    client_secret: str = Field(..., description="Google OAuth2 Client Secret")
    grant_type: str = Field(..., description="Google OAuth2 Grant Type")


class GoogleUserInfo(BaseModel):
    email: str = Field(..., description="User's email address from Google")
    name: str = Field(..., description="User's full name from Google")
    google_id: str = Field(..., description="User's unique Google ID (sub claim)")
    picture: str | None = Field(None, description="User's profile picture URL")
    email_verified: bool = Field(False, description="Whether email is verified by Google")


class JWTPayload(BaseModel):
    sub: str = Field(..., description="Subject - typically the user's email")
    email: str = Field(..., description="User's email address")
    name: str = Field(..., description="User's full name")
    google_id: str = Field(..., description="User's Google ID")
    exp: int = Field(..., description="Expiration timestamp")
    iat: int = Field(..., description="Issued at timestamp")
    user_id: int = Field(..., description="User ID from database")
    preferred_language: LanguageAlpha2 | None = Field(
        default=None,
        description="User's preferred language at token issue time",
    )


# Refresh Token Models


class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(..., description="The refresh token to use for getting new tokens")


class TokenPair(BaseModel):
    access_token: str = Field(..., description="JWT access token for API requests")
    refresh_token: str = Field(..., description="Refresh token for obtaining new access tokens")
    token_type: str = Field(default="Bearer", description="Token type")
    expires_in: int = Field(..., description="Access token expiration time in seconds")


class LogoutRequest(BaseModel):
    refresh_token: str = Field(..., description="The refresh token to revoke")
    all_devices: bool = Field(default=False, description="If true, logout from all devices")


class RefreshTokenMetadata(BaseModel):
    token_id: UUID = Field(..., description="Unique token identifier")
    device_info: str | None = Field(None, description="Device/browser information")
    created_at: datetime = Field(..., description="When the session was created")
    last_used_at: datetime | None = Field(None, description="Last time token was used")
    is_current: bool = Field(default=False, description="Whether this is the current session")


class ActiveSessionsResponse(BaseModel):
    sessions: list[RefreshTokenMetadata] = Field(..., description="List of active sessions")
    total_count: int = Field(..., description="Total number of active sessions")
