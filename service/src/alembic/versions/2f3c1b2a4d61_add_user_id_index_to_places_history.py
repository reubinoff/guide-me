"""add user_id index to places_history

Revision ID: 2f3c1b2a4d61
Revises: 1d48a362b6aa
Create Date: 2026-03-09 18:06:00.000000

"""

from collections.abc import Sequence
from typing import Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "2f3c1b2a4d61"
down_revision: Union[str, Sequence[str], None] = "1d48a362b6aa"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_index(op.f("ix_places_history_user_id"), "places_history", ["user_id"], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f("ix_places_history_user_id"), table_name="places_history")
