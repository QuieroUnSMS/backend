"""drop phone_e164 from identities

Revision ID: 004_drop_identity_phone
Revises: 003_drop_contacts
Create Date: 2026-12-01

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "004_drop_identity_phone"
down_revision: Union[str, Sequence[str], None] = "003_drop_contacts"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_index("uq_identities_phone_e164", table_name="identities")
    op.drop_column("identities", "phone_e164")


def downgrade() -> None:
    op.add_column(
        "identities",
        sa.Column("phone_e164", sa.String(length=16), nullable=True),
    )
    op.create_index(
        "uq_identities_phone_e164",
        "identities",
        ["phone_e164"],
        unique=True,
        postgresql_where=sa.text("phone_e164 IS NOT NULL"),
    )
