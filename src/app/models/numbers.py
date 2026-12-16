import re
import uuid
from datetime import datetime
from decimal import Decimal, InvalidOperation

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, validates

from app.db.base import Base

_CURRENCY_RE = re.compile(r"^[A-Z]{3}$")


def _normalize_canonical_name(field: str, value: str) -> str:
    """Trim whitespace, lowercase, and reject blank canonical registry names."""
    if not isinstance(value, str):
        raise ValueError(f"{field} must be a string")
    normalized = value.strip().lower()
    if not normalized:
        raise ValueError(f"{field} must not be blank")
    return normalized


def _require_non_empty(field: str, value: str, *, trim: bool = False) -> str:
    """Validate that a string field is non-empty, optionally trimming outer whitespace."""
    if not isinstance(value, str):
        raise ValueError(f"{field} must be a string")
    result = value.strip() if trim else value
    if not result.strip():
        raise ValueError(f"{field} must not be blank")
    return result


class Service(Base):
    """Extensible registry of canonical target verification services."""

    __tablename__ = "services"
    __table_args__ = (
        UniqueConstraint("name", name="uq_services_name"),
        CheckConstraint(
            "btrim(name) <> '' AND name = lower(btrim(name))",
            name="ck_services_name_normalized",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    @validates("name")
    def _validate_name(self, _key: str, value: str) -> str:
        return _normalize_canonical_name("service name", value)


class Provider(Base):
    """Extensible registry of external third-party SMS providers."""

    __tablename__ = "providers"
    __table_args__ = (
        UniqueConstraint("name", name="uq_providers_name"),
        CheckConstraint(
            "btrim(name) <> '' AND name = lower(btrim(name))",
            name="ck_providers_name_normalized",
        ),
        CheckConstraint(
            "btrim(alias) <> '' AND alias = btrim(alias)",
            name="ck_providers_alias_non_empty",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    alias: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    @validates("name")
    def _validate_name(self, _key: str, value: str) -> str:
        return _normalize_canonical_name("provider name", value)

    @validates("alias")
    def _validate_alias(self, _key: str, value: str) -> str:
        return _require_non_empty("provider alias", value, trim=True)


class Numbers(Base):
    """Append-only record of a user using a provider-supplied temporary phone number."""

    __tablename__ = "numbers"
    __table_args__ = (
        CheckConstraint(
            "btrim(phone_number) <> ''",
            name="ck_numbers_phone_non_empty",
        ),
        CheckConstraint(
            "price >= 0",
            name="ck_numbers_price_non_negative",
        ),
        CheckConstraint(
            "currency ~ '^[A-Z]{3}$'",
            name="ck_numbers_currency_iso4217",
        ),
        CheckConstraint(
            "btrim(provider_activation_id) <> ''",
            name="ck_numbers_activation_id_non_empty",
        ),
        Index("ix_numbers_identity_created_at", "identity_id", "created_at"),
        Index("ix_numbers_service_id", "service_id"),
        Index("ix_numbers_provider_id", "provider_id"),
        Index("ix_numbers_phone_number", "phone_number"),
        Index("ix_numbers_provider_activation_id", "provider_activation_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    identity_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("identities.id", ondelete="RESTRICT"),
        nullable=False,
    )
    service_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("services.id", ondelete="RESTRICT"),
        nullable=False,
    )
    provider_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("providers.id", ondelete="RESTRICT"),
        nullable=False,
    )
    phone_number: Mapped[str] = mapped_column(String(64), nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    provider_activation_id: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    @validates("phone_number")
    def _validate_phone_number(self, _key: str, value: str) -> str:
        return _require_non_empty("phone_number", value, trim=False)

    @validates("provider_activation_id")
    def _validate_provider_activation_id(self, _key: str, value: str) -> str:
        return _require_non_empty("provider_activation_id", value, trim=False)

    @validates("price")
    def _validate_price(self, _key: str, value: Decimal | int | str) -> Decimal:
        if isinstance(value, bool):
            raise ValueError("price must be a non-negative decimal")
        try:
            parsed = Decimal(value) if not isinstance(value, Decimal) else value
        except (InvalidOperation, TypeError) as exc:
            raise ValueError("price must be a valid decimal") from exc
        if not parsed.is_finite() or parsed < Decimal("0"):
            raise ValueError("price must be a finite non-negative decimal")
        return parsed

    @validates("currency")
    def _validate_currency(self, _key: str, value: str) -> str:
        if not isinstance(value, str) or not _CURRENCY_RE.fullmatch(value):
            raise ValueError("currency must be a 3-letter uppercase ISO 4217 code")
        return value
