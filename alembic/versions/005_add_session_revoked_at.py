"""add revoked_at to session_credentials

Revision ID: 005_add_session_revoked_at
Revises: 004_drop_identity_phone
Create Date: 2026-12-14

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "005_add_session_revoked_at"
down_revision: Union[str, Sequence[str], None] = "004_drop_identity_phone"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "session_credentials",
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("session_credentials", "revoked_at")
