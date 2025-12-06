from pydantic import BaseModel, Field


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
