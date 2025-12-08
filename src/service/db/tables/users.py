from sqlmodel import Field

from .base_table import AuditHistoryBaseTable


class UsersTable(AuditHistoryBaseTable, table=True):
    __tablename__ = "users"
    id: int = Field(primary_key=True)
    email: str = Field(nullable=False, description="User email", unique=True, index=True)
    name: str = Field(nullable=False, description="User name")
    picture: str = Field(nullable=False, description="User picture")
    google_id: str = Field(nullable=False, description="Google ID", unique=True, index=True)
