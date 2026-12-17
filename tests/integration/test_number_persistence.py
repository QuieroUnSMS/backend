import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from app.models.identity import Identity
from app.models.numbers import Numbers, Service, SmsProvider


def test_persist_number_usage_for_guest_and_registered_identities(db_session) -> None:
    guest = Identity(registration_status="guest")
    registered = Identity(registration_status="registered", email="buyer@example.com")
    service = Service(name="google")
    db_session.add_all([guest, registered, service])
    db_session.flush()

    guest_number = Numbers(
        identity_id=guest.id,
        service_id=service.id,
        provider=SmsProvider.GRIZZLY_SMS,
        phone_number="525512345678",
        price=Decimal("0"),
        currency="MXN",
        provider_activation_id="act-001",
    )
    reg_number = Numbers(
        identity_id=registered.id,
        service_id=service.id,
        provider=SmsProvider.GRIZZLY_SMS,
        phone_number="+52 55 9876 5432",
        price=Decimal("0.0850"),
        currency="USD",
        provider_activation_id="act-002",
    )
    db_session.add_all([guest_number, reg_number])
    db_session.commit()

    rows = list(db_session.scalars(select(Numbers).order_by(Numbers.created_at)))
    assert len(rows) == 2
    assert rows[0].identity_id == guest.id
    assert rows[0].provider == "grizzly_sms"
    assert rows[0].price == Decimal("0.0000")
    assert rows[0].currency == "MXN"
    assert rows[0].created_at is not None
    assert rows[1].identity_id == registered.id
    assert rows[1].price == Decimal("0.0850")
    assert rows[1].phone_number == "+52 55 9876 5432"


def test_rejects_unknown_foreign_keys(db_session) -> None:
    identity = Identity(registration_status="guest")
    service = Service(name="facebook")
    db_session.add_all([identity, service])
    db_session.commit()

    for kwargs in [
        {"identity_id": uuid.uuid4(), "service_id": service.id},
        {"identity_id": identity.id, "service_id": uuid.uuid4()},
    ]:
        row = Numbers(
            provider=SmsProvider.GRIZZLY_SMS,
            phone_number="525500000000",
            price=Decimal("1.00"),
            currency="USD",
            provider_activation_id="act-fk",
            **kwargs,
        )
        with pytest.raises(IntegrityError):
            with db_session.begin_nested():
                db_session.add(row)
                db_session.flush()


def test_postgres_check_constraints_reject_invalid_direct_sql(db_session) -> None:
    identity = Identity(registration_status="guest")
    service = Service(name="youtube")
    db_session.add_all([identity, service])
    db_session.commit()

    invalid_inserts = [
        # Negative price
        (
            "INSERT INTO numbers (id, identity_id, service_id, provider, phone_number, price, currency, provider_activation_id) "
            "VALUES (:id, :identity_id, :service_id, 'grizzly_sms', '52551234', -1.0, 'USD', 'act-1')",
            {"id": uuid.uuid4(), "identity_id": identity.id, "service_id": service.id},
        ),
        # Malformed currency
        (
            "INSERT INTO numbers (id, identity_id, service_id, provider, phone_number, price, currency, provider_activation_id) "
            "VALUES (:id, :identity_id, :service_id, 'grizzly_sms', '52551234', 1.0, 'mxn', 'act-1')",
            {"id": uuid.uuid4(), "identity_id": identity.id, "service_id": service.id},
        ),
        # Blank phone_number
        (
            "INSERT INTO numbers (id, identity_id, service_id, provider, phone_number, price, currency, provider_activation_id) "
            "VALUES (:id, :identity_id, :service_id, 'grizzly_sms', '   ', 1.0, 'USD', 'act-1')",
            {"id": uuid.uuid4(), "identity_id": identity.id, "service_id": service.id},
        ),
        # Blank provider_activation_id
        (
            "INSERT INTO numbers (id, identity_id, service_id, provider, phone_number, price, currency, provider_activation_id) "
            "VALUES (:id, :identity_id, :service_id, 'grizzly_sms', '52551234', 1.0, 'USD', '   ')",
            {"id": uuid.uuid4(), "identity_id": identity.id, "service_id": service.id},
        ),
        # Blank or unnormalized provider
        (
            "INSERT INTO numbers (id, identity_id, service_id, provider, phone_number, price, currency, provider_activation_id) "
            "VALUES (:id, :identity_id, :service_id, 'GrizzlySMS', '52551234', 1.0, 'USD', 'act-1')",
            {"id": uuid.uuid4(), "identity_id": identity.id, "service_id": service.id},
        ),
        # Blank service name
        ("INSERT INTO services (id, name) VALUES (:id, '   ')", {"id": uuid.uuid4()}),
        # Untrimmed service name
        ("INSERT INTO services (id, name) VALUES (:id, ' google ')", {"id": uuid.uuid4()}),
    ]

    for sql, params in invalid_inserts:
        with pytest.raises(IntegrityError):
            with db_session.begin_nested():
                db_session.execute(text(sql), params)


def test_extensible_services_enforce_canonical_uniqueness(db_session) -> None:
    services = [Service(name="youtube"), Service(name="other"), Service(name="tiktok")]
    db_session.add_all(services)
    db_session.commit()
    assert all(s.created_at is not None for s in services)

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(Service(name="  YouTube  "))
            db_session.flush()

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.execute(
                text("INSERT INTO services (id, name) VALUES (:id, 'Google')"),
                {"id": uuid.uuid4()},
            )


def test_recycled_phone_numbers_and_duplicate_activation_ids_chronological(db_session) -> None:
    user_a = Identity(registration_status="guest")
    user_b = Identity(registration_status="registered", email="userb@example.com")
    svc_google = Service(name="google")
    svc_fb = Service(name="facebook")
    db_session.add_all([user_a, user_b, svc_google, svc_fb])
    db_session.flush()

    recycled_phone = "525511223344"
    t0 = datetime(2026, 12, 16, 10, 0, 0, tzinfo=timezone.utc)
    u1 = Numbers(
        identity_id=user_a.id,
        service_id=svc_google.id,
        provider=SmsProvider.GRIZZLY_SMS,
        phone_number=recycled_phone,
        price=Decimal("10.00"),
        currency="MXN",
        provider_activation_id="shared-act-1",
        created_at=t0 + timedelta(minutes=1),
    )
    u3 = Numbers(
        identity_id=user_a.id,
        service_id=svc_fb.id,
        provider=SmsProvider.GRIZZLY_SMS,
        phone_number=recycled_phone,
        price=Decimal("0.50"),
        currency="USD",
        provider_activation_id="shared-act-1",
        created_at=t0 + timedelta(minutes=3),
    )
    u2 = Numbers(
        identity_id=user_a.id,
        service_id=svc_google.id,
        provider=SmsProvider.GRIZZLY_SMS,
        phone_number=recycled_phone,
        price=Decimal("10.00"),
        currency="MXN",
        provider_activation_id="shared-act-1",
        created_at=t0 + timedelta(minutes=2),
    )
    u4 = Numbers(
        identity_id=user_b.id,
        service_id=svc_fb.id,
        provider=SmsProvider.GRIZZLY_SMS,
        phone_number=recycled_phone,
        price=Decimal("0.75"),
        currency="USD",
        provider_activation_id="shared-act-2",
        created_at=t0 + timedelta(minutes=4),
    )
    db_session.add_all([u1, u3, u2, u4])
    db_session.commit()

    persisted = list(
        db_session.scalars(
            select(Numbers)
            .where(Numbers.phone_number == recycled_phone)
            .order_by(Numbers.created_at)
        )
    )
    assert len(persisted) == 4
    assert [p.id for p in persisted] == [u1.id, u2.id, u3.id, u4.id]


def test_on_delete_restrict_protects_referenced_identity_and_service(db_session) -> None:
    identity = Identity(registration_status="guest")
    service = Service(name="whatsapp")
    db_session.add_all([identity, service])
    db_session.flush()

    db_session.add(
        Numbers(
            identity_id=identity.id,
            service_id=service.id,
            provider=SmsProvider.GRIZZLY_SMS,
            phone_number="525544332211",
            price=Decimal("5.00"),
            currency="MXN",
            provider_activation_id="act-restrict",
        )
    )
    db_session.commit()

    for table, row_id in [
        ("identities", identity.id),
        ("services", service.id),
    ]:
        with pytest.raises(IntegrityError):
            with db_session.begin_nested():
                db_session.execute(
                    text(f"DELETE FROM {table} WHERE id = :id"),
                    {"id": row_id},
                )


def test_alembic_006_upgrade_downgrade_roundtrip(database_url: str, monkeypatch) -> None:
    from pathlib import Path

    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine, inspect

    from app.core.config import get_settings
    from app.db.base import Base

    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()

    repo_root = Path(__file__).resolve().parents[2]
    cfg = Config(str(repo_root / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", database_url)

    eng = create_engine(database_url, pool_pre_ping=True)
    try:
        with eng.begin() as conn:
            conn.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))

        command.upgrade(cfg, "005_add_session_revoked_at")
        assert inspect(eng).has_table("identity_purchase_history_entries")

        command.upgrade(cfg, "head")
        insp_up = inspect(eng)
        assert not insp_up.has_table("identity_purchase_history_entries")
        assert not insp_up.has_table("providers")
        assert insp_up.has_table("services")
        assert insp_up.has_table("numbers")

        assert {u["name"] for u in insp_up.get_unique_constraints("services")} >= {"uq_services_name"}
        assert {idx["name"] for idx in insp_up.get_indexes("numbers")} >= {
            "ix_numbers_identity_created_at",
            "ix_numbers_service_id",
            "ix_numbers_provider",
            "ix_numbers_phone_number",
            "ix_numbers_provider_activation_id",
        }
        fks = {fk["referred_table"]: fk for fk in insp_up.get_foreign_keys("numbers")}
        assert set(fks.keys()) == {"identities", "services"}
        for table_name, fk in fks.items():
            assert fk["options"].get("ondelete") == "RESTRICT", f"FK to {table_name} not RESTRICT"

        command.downgrade(cfg, "005_add_session_revoked_at")
        insp_down = inspect(eng)
        assert insp_down.has_table("identity_purchase_history_entries")
        assert not insp_down.has_table("numbers")
        assert not insp_down.has_table("services")

        command.upgrade(cfg, "head")
        insp_reup = inspect(eng)
        assert not insp_reup.has_table("identity_purchase_history_entries")
        assert not insp_reup.has_table("providers")
        assert insp_reup.has_table("numbers")
    finally:
        with eng.begin() as conn:
            conn.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
        Base.metadata.create_all(eng)
        eng.dispose()
        get_settings.cache_clear()
