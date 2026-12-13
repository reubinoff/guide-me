from pydantic import BaseModel, Field
from pydantic_extra_types.language_code import LanguageAlpha2


class UserInfoResponse(BaseModel):
    email: str = Field(..., description="User email")
    name: str = Field(..., description="User name")
    picture: str | None = Field(None, description="User picture")
    google_id: str = Field(..., description="Google ID")
    preferred_language: LanguageAlpha2 = Field(..., description="Preferred language")
