from fastapi import APIRouter, Depends, FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr
import pytest

from app.api.dependencies import get_app_settings, require_admin_token
from app.api.routes import admin as admin_routes
from app.core.config import Settings, get_settings
from app.core.exceptions import InvalidAdminTokenError
from app.main import app, invalid_admin_token_handler

UNIFORM_ERROR = {"detail": "Token de administrador no válido o ausente"}


@pytest.fixture()
def guard_client(monkeypatch: pytest.MonkeyPatch):
    test_app = FastAPI()
    test_app.add_exception_handler(InvalidAdminTokenError, invalid_admin_token_handler)
    probe_router = APIRouter(
        prefix="/admin",
        dependencies=[Depends(require_admin_token)],
    )

    @probe_router.get("/probe")
    def probe() -> dict[str, str]:
        return {"ok": "yes"}

    test_app.include_router(probe_router)
    monkeypatch.setenv("ADMIN_TOKEN", "live-admin-secret-xyz")
    get_settings.cache_clear()
    try:
        with TestClient(test_app) as test_client:
            yield test_client
    finally:
        get_settings.cache_clear()


def test_admin_router_configured_with_namespace_prefix_and_guard() -> None:
    assert admin_routes.router.prefix == "/admin"
    assert any(
        getattr(dep, "dependency", None) is require_admin_token
        for dep in admin_routes.router.dependencies
    )


def test_admin_guard_allows_valid_bearer_token(guard_client: TestClient) -> None:
    res = guard_client.get(
        "/admin/probe",
        headers={"Authorization": "Bearer live-admin-secret-xyz"},
    )
    assert res.status_code == 200
    assert res.json() == {"ok": "yes"}


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": ""},
        {"Authorization": "Basic bGl2ZS1hZG1pbi1zZWNyZXQteHl6"},
        {"Authorization": "Bearer "},
        {"Authorization": "Bearer    "},
        {"Authorization": "Bearer wrong-token"},
        {"Authorization": "Bearer Live-Admin-Secret-Xyz"},
        {"Authorization": "Bearer  live-admin-secret-xyz"},
    ],
)
def test_admin_guard_rejects_unauthorized_requests_uniformly(
    guard_client: TestClient,
    headers: dict[str, str],
) -> None:
    res = guard_client.get("/admin/probe", headers=headers)
    assert res.status_code == 401
    assert res.json() == UNIFORM_ERROR
    assert "live-admin-secret-xyz" not in res.text
    for value in headers.values():
        if len(value) > 7:
            assert value not in res.text


@pytest.mark.parametrize("configured_value", [None, "", "   "])
def test_admin_guard_fails_closed_when_token_unconfigured(
    guard_client: TestClient,
    configured_value: str | None,
) -> None:
    override_settings = Settings(
        _env_file=None,
        admin_token=None if configured_value is None else SecretStr(configured_value),
    )
    guard_client.app.dependency_overrides[get_app_settings] = lambda: override_settings
    try:
        for headers in ({}, {"Authorization": "Bearer anything"}):
            res = guard_client.get("/admin/probe", headers=headers)
            assert res.status_code == 401
            assert res.json() == UNIFORM_ERROR
    finally:
        guard_client.app.dependency_overrides.pop(get_app_settings, None)


def test_admin_and_customer_credentials_are_strictly_isolated(
    client,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ADMIN_TOKEN", "isolated-admin-secret")
    get_settings.cache_clear()
    try:
        session_res = client.post("/session")
        assert session_res.status_code == 201
        customer_token = session_res.json()["session_token"]

        admin_res = client.get(
            "/admin/status",
            headers={"Authorization": f"Bearer {customer_token}"},
        )
        assert admin_res.status_code == 401
        assert admin_res.json() == UNIFORM_ERROR

        me_res = client.get(
            "/me",
            headers={"Authorization": "Bearer isolated-admin-secret"},
        )
        assert me_res.status_code == 401
    finally:
        get_settings.cache_clear()


@pytest.fixture()
def admin_client(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("ADMIN_TOKEN", "live-admin-secret-xyz")
    get_settings.cache_clear()
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        get_settings.cache_clear()


def test_admin_status_succeeds_with_valid_token(admin_client: TestClient) -> None:
    res = admin_client.get(
        "/admin/status",
        headers={"Authorization": "Bearer live-admin-secret-xyz"},
    )
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_admin_status_rejects_missing_or_invalid_token(admin_client: TestClient) -> None:
    for headers in ({}, {"Authorization": "Bearer wrong-token"}):
        res = admin_client.get("/admin/status", headers=headers)
        assert res.status_code == 401
        assert res.json() == UNIFORM_ERROR


def test_new_route_mounted_on_admin_router_inherits_token_protection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fresh_admin_router = APIRouter(
        prefix=admin_routes.router.prefix,
        tags=admin_routes.router.tags,
        dependencies=list(admin_routes.router.dependencies),
    )

    @fresh_admin_router.get("/inherited-check")
    def inherited_check() -> dict[str, str]:
        return {"inherited": "true"}

    test_app = FastAPI()
    test_app.add_exception_handler(InvalidAdminTokenError, invalid_admin_token_handler)
    test_app.include_router(fresh_admin_router)

    monkeypatch.setenv("ADMIN_TOKEN", "inherited-secret")
    get_settings.cache_clear()
    try:
        with TestClient(test_app) as test_client:
            denied = test_client.get("/admin/inherited-check")
            assert denied.status_code == 401
            assert denied.json() == UNIFORM_ERROR

            allowed = test_client.get(
                "/admin/inherited-check",
                headers={"Authorization": "Bearer inherited-secret"},
            )
            assert allowed.status_code == 200
            assert allowed.json() == {"inherited": "true"}
    finally:
        get_settings.cache_clear()


def test_admin_token_rotation_immediately_invalidates_retired_token(
    admin_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    initial_ok = admin_client.get(
        "/admin/status",
        headers={"Authorization": "Bearer live-admin-secret-xyz"},
    )
    assert initial_ok.status_code == 200

    monkeypatch.setenv("ADMIN_TOKEN", "rotated-admin-secret-456")
    get_settings.cache_clear()

    retired_res = admin_client.get(
        "/admin/status",
        headers={"Authorization": "Bearer live-admin-secret-xyz"},
    )
    assert retired_res.status_code == 401
    assert retired_res.json() == UNIFORM_ERROR

    rotated_res = admin_client.get(
        "/admin/status",
        headers={"Authorization": "Bearer rotated-admin-secret-456"},
    )
    assert rotated_res.status_code == 200
    assert rotated_res.json() == {"status": "ok"}
