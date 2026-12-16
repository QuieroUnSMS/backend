"""replace identity_purchase_history_entries with services, providers, and numbers

Revision ID: 006_add_numbers_tables
Revises: 005_add_session_revoked_at
Create Date: 2026-12-16

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "006_add_numbers_tables"
down_revision: Union[str, Sequence[str], None] = "005_add_session_revoked_at"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    if sa.inspect(bind).has_table("identity_purchase_history_entries"):
        op.drop_index(
            "ix_identity_purchase_history_identity_id",
            table_name="identity_purchase_history_entries",
        )
        op.drop_table("identity_purchase_history_entries")

    op.create_table(
        "services",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name", name="uq_services_name"),
        sa.CheckConstraint(
            "btrim(name) <> '' AND name = lower(btrim(name))",
            name="ck_services_name_normalized",
        ),
    )

    op.create_table(
        "providers",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("alias", sa.String(length=120), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name", name="uq_providers_name"),
        sa.CheckConstraint(
            "btrim(name) <> '' AND name = lower(btrim(name))",
            name="ck_providers_name_normalized",
        ),
        sa.CheckConstraint(
            "btrim(alias) <> '' AND alias = btrim(alias)",
            name="ck_providers_alias_non_empty",
        ),
    )

    op.create_table(
        "numbers",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("identity_id", sa.Uuid(), nullable=False),
        sa.Column("service_id", sa.Uuid(), nullable=False),
        sa.Column("provider_id", sa.Uuid(), nullable=False),
        sa.Column("phone_number", sa.String(length=64), nullable=False),
        sa.Column("price", sa.Numeric(precision=12, scale=4), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("provider_activation_id", sa.String(length=128), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["identity_id"], ["identities.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["service_id"], ["services.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["provider_id"], ["providers.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint("btrim(phone_number) <> ''", name="ck_numbers_phone_non_empty"),
        sa.CheckConstraint("price >= 0", name="ck_numbers_price_non_negative"),
        sa.CheckConstraint("currency ~ '^[A-Z]{3}$'", name="ck_numbers_currency_iso4217"),
        sa.CheckConstraint(
            "btrim(provider_activation_id) <> ''",
            name="ck_numbers_activation_id_non_empty",
        ),
    )
    op.create_index(
        "ix_numbers_identity_created_at",
        "numbers",
        ["identity_id", "created_at"],
    )
    op.create_index("ix_numbers_service_id", "numbers", ["service_id"])
    op.create_index("ix_numbers_provider_id", "numbers", ["provider_id"])
    op.create_index("ix_numbers_phone_number", "numbers", ["phone_number"])
    op.create_index(
        "ix_numbers_provider_activation_id",
        "numbers",
        ["provider_activation_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_numbers_provider_activation_id", table_name="numbers")
    op.drop_index("ix_numbers_phone_number", table_name="numbers")
    op.drop_index("ix_numbers_provider_id", table_name="numbers")
    op.drop_index("ix_numbers_service_id", table_name="numbers")
    op.drop_index("ix_numbers_identity_created_at", table_name="numbers")
    op.drop_table("numbers")
    op.drop_table("providers")
    op.drop_table("services")

    op.create_table(
        "identity_purchase_history_entries",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("identity_id", sa.Uuid(), nullable=False),
        sa.Column("summary", sa.String(length=255), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["identity_id"], ["identities.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_identity_purchase_history_identity_id",
        "identity_purchase_history_entries",
        ["identity_id"],
    )
