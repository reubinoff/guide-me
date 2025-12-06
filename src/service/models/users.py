from pydantic import BaseModel, Field


class UserInfoResponse(BaseModel):
    email: str = Field(..., description="User email")
    name: str = Field(..., description="User name")
    picture: str = Field(..., description="User picture")
    google_id: str = Field(..., description="Google ID")
