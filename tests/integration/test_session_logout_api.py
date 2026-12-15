import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from sqlalchemy.orm import sessionmaker

from app.core.security import generate_session_token, hash_session_token
from app.models.identity import Identity, SessionCredential
from app.repositories.identity_repository import SqlAlchemyIdentityRepository
from app.repositories.session_credential_repository import (
    SqlAlchemySessionCredentialRepository,
)
from app.services.session_service import SessionService


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_guest_logout_revokes_session_and_preserves_data(client, db_session) -> None:
    created = client.post("/session")
    assert created.status_code == 201
    token = created.json()["session_token"]
    identity_id = uuid.UUID(created.json()["identity"]["id"])

    assert (
        client.put(
            "/me/checkout-state",
            headers=_auth(token),
            json={"state": {"step": "payment"}},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/me/purchase-history",
            headers=_auth(token),
            json={"summary": "Guest order"},
        ).status_code
        == 201
    )

    logout = client.delete("/session", headers=_auth(token))
    assert logout.status_code == 204
    assert logout.text == ""

    for method, path, kwargs in [
        ("GET", "/me", {}),
        ("GET", "/me/checkout-state", {}),
        ("PUT", "/me/checkout-state", {"json": {"state": {"step": "other"}}}),
        ("GET", "/me/purchase-history", {}),
        ("POST", "/me/purchase-history", {"json": {"summary": "Blocked"}}),
        ("POST", "/me/registration", {"json": {"email": "blocked@example.com"}}),
        ("POST", "/session", {}),
    ]:
        res = client.request(method, path, headers=_auth(token), **kwargs)
        assert res.status_code == 401, f"{method} {path} returned {res.status_code}"
        assert res.json()["detail"] == "Sesión no válida o ausente"

    identity_repo = SqlAlchemyIdentityRepository(db_session)
    assert identity_repo.get_by_id(identity_id) is not None
    checkout = identity_repo.get_checkout(identity_id)
    assert checkout is not None
    assert checkout.state == {"step": "payment"}
    purchases = identity_repo.list_purchases(identity_id)
    assert len(purchases) == 1
    assert purchases[0].summary == "Guest order"


def test_registered_logout_preserves_identity_and_isolates_sibling_session(
    client, db_session
) -> None:
    created = client.post("/session")
    assert created.status_code == 201
    token_a = created.json()["session_token"]
    identity_id = uuid.UUID(created.json()["identity"]["id"])

    assert (
        client.put(
            "/me/checkout-state",
            headers=_auth(token_a),
            json={"state": {"step": "confirm"}},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/me/purchase-history",
            headers=_auth(token_a),
            json={"summary": "Registered order"},
        ).status_code
        == 201
    )
    reg = client.post(
        "/me/registration",
        headers=_auth(token_a),
        json={"email": "registered-logout@example.com"},
    )
    assert reg.status_code == 200

    token_b = generate_session_token()
    SqlAlchemySessionCredentialRepository(db_session).create(
        identity_id, hash_session_token(token_b)
    )

    logout_a = client.delete("/session", headers=_auth(token_a))
    assert logout_a.status_code == 204

    assert client.get("/me", headers=_auth(token_a)).status_code == 401

    me_b = client.get("/me", headers=_auth(token_b))
    assert me_b.status_code == 200
    assert me_b.json()["email"] == "registered-logout@example.com"
    assert client.get("/me/checkout-state", headers=_auth(token_b)).json()["state"] == {
        "step": "confirm"
    }
    history_b = client.get("/me/purchase-history", headers=_auth(token_b)).json()
    assert len(history_b) == 1
    assert history_b[0]["summary"] == "Registered order"


def test_fresh_session_after_logout_is_isolated(client) -> None:
    first = client.post("/session")
    assert first.status_code == 201
    token_1 = first.json()["session_token"]
    identity_1 = first.json()["identity"]["id"]

    assert (
        client.put(
            "/me/checkout-state",
            headers=_auth(token_1),
            json={"state": {"step": "checkout"}},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/me/purchase-history",
            headers=_auth(token_1),
            json={"summary": "Prior purchase"},
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/me/registration",
            headers=_auth(token_1),
            json={"email": "fresh-isolation@example.com"},
        ).status_code
        == 200
    )

    assert client.delete("/session", headers=_auth(token_1)).status_code == 204
    assert client.post("/session", headers=_auth(token_1)).status_code == 401

    second = client.post("/session")
    assert second.status_code == 201
    token_2 = second.json()["session_token"]
    identity_2 = second.json()["identity"]["id"]

    assert token_2 != token_1
    assert identity_2 != identity_1
    assert second.json()["identity"]["registration_status"] == "guest"
    assert second.json()["identity"]["email"] is None
    assert client.get("/me/checkout-state", headers=_auth(token_2)).json()["state"] == {}
    assert client.get("/me/purchase-history", headers=_auth(token_2)).json() == []

    conflict = client.post(
        "/me/registration",
        headers=_auth(token_2),
        json={"email": "fresh-isolation@example.com"},
    )
    assert conflict.status_code == 409


def test_logout_rejects_missing_malformed_and_unknown_credentials(client) -> None:
    for headers in [
        {},
        {"Authorization": ""},
        {"Authorization": "Bearer    "},
        {"Authorization": "Basic dXNlcjpwYXNz"},
        _auth("unknown-or-fabricated-token"),
    ]:
        res = client.delete("/session", headers=headers)
        assert res.status_code == 401
        assert res.json()["detail"] == "Sesión no válida o ausente"


def test_logout_repeated_is_idempotent_and_preserves_timestamps(client, db_session) -> None:
    created = client.post("/session")
    assert created.status_code == 201
    token = created.json()["session_token"]

    assert client.get("/me", headers=_auth(token)).status_code == 200
    cred_repo = SqlAlchemySessionCredentialRepository(db_session)
    cred_before = cred_repo.get_by_hash(hash_session_token(token), touch_last_used=False)
    assert cred_before is not None
    last_used_before = cred_before.last_used_at

    first_logout = client.delete("/session", headers=_auth(token))
    assert first_logout.status_code == 204

    cred_after_first = cred_repo.get_by_hash(hash_session_token(token), touch_last_used=False)
    assert cred_after_first is not None
    assert cred_after_first.revoked_at is not None
    assert cred_after_first.last_used_at == last_used_before
    first_revoked_at = cred_after_first.revoked_at

    second_logout = client.delete("/session", headers=_auth(token))
    assert second_logout.status_code == 204

    cred_after_second = cred_repo.get_by_hash(hash_session_token(token), touch_last_used=False)
    assert cred_after_second is not None
    assert cred_after_second.revoked_at == first_revoked_at
    assert cred_after_second.last_used_at == last_used_before

    assert client.get("/me", headers=_auth(token)).status_code == 401


def test_suspended_identity_can_logout_without_lifting_suspension(
    client, db_session
) -> None:
    created = client.post("/session")
    assert created.status_code == 201
    token = created.json()["session_token"]
    identity_id = uuid.UUID(created.json()["identity"]["id"])

    identity_repo = SqlAlchemyIdentityRepository(db_session)
    identity = identity_repo.get_by_id(identity_id)
    assert identity is not None
    suspended_at = datetime.now(timezone.utc)
    identity_repo.suspend(identity, suspended_at)

    assert client.get("/me", headers=_auth(token)).status_code == 403

    logout = client.delete("/session", headers=_auth(token))
    assert logout.status_code == 204
    assert logout.text == ""

    db_session.expire_all()
    refreshed = identity_repo.get_by_id(identity_id)
    assert refreshed is not None
    assert refreshed.suspended_at is not None

    after_logout = client.get("/me", headers=_auth(token))
    assert after_logout.status_code == 401
    assert after_logout.json()["detail"] == "Sesión no válida o ausente"


def test_concurrent_logout_requests_are_safe_and_idempotent(engine) -> None:
    SessionLocal = sessionmaker(bind=engine)
    setup_session = SessionLocal()
    token = generate_session_token()
    identity_id: uuid.UUID | None = None
    try:
        identity = SqlAlchemyIdentityRepository(setup_session).create_guest()
        identity_id = identity.id
        SqlAlchemySessionCredentialRepository(setup_session).create(
            identity.id, hash_session_token(token)
        )
    finally:
        setup_session.close()

    def _run_logout() -> None:
        session = SessionLocal()
        try:
            service = SessionService(
                SqlAlchemyIdentityRepository(session),
                SqlAlchemySessionCredentialRepository(session),
            )
            service.logout(token)
        finally:
            session.close()

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(_run_logout)
            f2 = pool.submit(_run_logout)
            f1.result()
            f2.result()

        verify_session = SessionLocal()
        try:
            cred = SqlAlchemySessionCredentialRepository(verify_session).get_by_hash(
                hash_session_token(token), touch_last_used=False
            )
            assert cred is not None
            assert cred.revoked_at is not None
        finally:
            verify_session.close()
    finally:
        if identity_id is not None:
            cleanup_session = SessionLocal()
            try:
                cleanup_session.query(SessionCredential).filter(
                    SessionCredential.identity_id == identity_id
                ).delete()
                cleanup_session.query(Identity).filter(Identity.id == identity_id).delete()
                cleanup_session.commit()
            finally:
                cleanup_session.close()
