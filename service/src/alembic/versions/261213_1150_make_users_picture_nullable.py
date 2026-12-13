"""make users.picture nullable

Revision ID: a1b2c3d4e5f6
Revises: 2f3c1b2a4d61
Create Date: 2026-12-13T11:50:35.764197
"""

from collections.abc import Sequence
from typing import Union

import sqlalchemy as sa

from alembic import op

revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, None] = "2f3c1b2a4d61"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column(
        "users",
        "picture",
        existing_type=sa.String(),
        nullable=True,
    )


def downgrade() -> None:
    op.execute("UPDATE users SET picture = '' WHERE picture IS NULL")
    op.alter_column(
        "users",
        "picture",
        existing_type=sa.String(),
        nullable=False,
    )
