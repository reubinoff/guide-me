from pydantic_extra_types.language_code import LanguageAlpha2
from sqlmodel import Field

from .base_table import AuditHistoryBaseTable


class UsersTable(AuditHistoryBaseTable, table=True):
    __tablename__ = "users"
    id: int = Field(default=None, primary_key=True)
    email: str = Field(nullable=False, description="User email", unique=True, index=True)
    name: str = Field(nullable=False, description="User name")
    picture: str | None = Field(default=None, nullable=True, description="User picture")
    google_id: str = Field(nullable=False, description="Google ID", unique=True, index=True)
    preferred_language: LanguageAlpha2 = Field(nullable=False, description="Preferred language", default="en")
