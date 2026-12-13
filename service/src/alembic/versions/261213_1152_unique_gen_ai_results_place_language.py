"""unique active gen_ai_results place/language

Revision ID: b2c3d4e5f607
Revises: a1b2c3d4e5f6
Create Date: 2026-12-13T11:52:09.303525+00:00
"""

from collections.abc import Sequence
from typing import Union

from alembic import op

revision: str = "b2c3d4e5f607"
down_revision: Union[str, None] = "a1b2c3d4e5f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Keep the richest row per place/language; soft-delete the rest before indexing.
    op.execute(
        """
        WITH ranked AS (
            SELECT id,
                   ROW_NUMBER() OVER (
                       PARTITION BY place_id, language
                       ORDER BY
                           CASE WHEN COALESCE(NULLIF(BTRIM(summary), ''), NULL) IS NOT NULL THEN 1 ELSE 0 END DESC,
                           CASE WHEN guide_speech IS NOT NULL THEN 1 ELSE 0 END DESC,
                           CASE WHEN guide_text_speech IS NOT NULL THEN 1 ELSE 0 END DESC,
                           updated_at DESC NULLS LAST,
                           id DESC
                   ) AS rn
            FROM gen_ai_results
            WHERE deleted_at IS NULL
        )
        UPDATE gen_ai_results AS g
        SET deleted_at = NOW()
        FROM ranked
        WHERE g.id = ranked.id AND ranked.rn > 1
        """
    )
    op.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS uq_gen_ai_results_place_language_active
        ON gen_ai_results (place_id, language)
        WHERE deleted_at IS NULL
        """
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS uq_gen_ai_results_place_language_active")
