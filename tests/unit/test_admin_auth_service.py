import logging
from pathlib import Path

import pytest
from pydantic import SecretStr

from app.core.config import Settings
from app.core.exceptions import InvalidAdminTokenError
from app.core.security import verify_constant_time_token
from app.services.admin_auth_service import AdminAuthService


def test_verify_constant_time_token_exact_match() -> None:
    assert verify_constant_time_token("super-secret-token", "super-secret-token") is True


def test_verify_constant_time_token_case_mismatch_rejected() -> None:
    assert verify_constant_time_token("Super-Secret-Token", "super-secret-token") is False


@pytest.mark.parametrize(
    "presented",
    [
        " super-secret-token",
        "super-secret-token ",
        " super-secret-token ",
        "\tsuper-secret-token",
    ],
)
def test_verify_constant_time_token_whitespace_mismatch_rejected(
    presented: str,
) -> None:
    assert verify_constant_time_token(presented, "super-secret-token") is False


@pytest.mark.parametrize(
    "presented",
    [
        "super-secret",
        "super-secret-token-extra",
        "",
    ],
)
def test_verify_constant_time_token_truncated_or_extended_rejected(
    presented: str,
) -> None:
    assert verify_constant_time_token(presented, "super-secret-token") is False


def test_verify_constant_time_token_utf8_characters() -> None:
    assert verify_constant_time_token("clave-ñ-🔐", "clave-ñ-🔐") is True
    assert verify_constant_time_token("clave-n-🔐", "clave-ñ-🔐") is False


def test_admin_auth_service_accepts_exact_configured_token(
    caplog: pytest.LogCaptureFixture,
) -> None:
    secret = "admin-secret-value-123"
    service = AdminAuthService(SecretStr(secret))

    with caplog.at_level(logging.DEBUG):
        service.verify_token(secret)

    assert caplog.records == []


@pytest.mark.parametrize(
    "presented",
    [
        None,
        "",
        "   ",
        "\t\n",
        "wrong-token",
        "Admin-Secret-Value-123",
        " admin-secret-value-123",
        "admin-secret-value-123 ",
        "admin-secret-value-12",
    ],
)
def test_admin_auth_service_rejects_missing_blank_or_mismatched_tokens(
    presented: str | None,
    caplog: pytest.LogCaptureFixture,
) -> None:
    configured = "admin-secret-value-123"
    service = AdminAuthService(SecretStr(configured))

    with caplog.at_level(logging.DEBUG):
        with pytest.raises(InvalidAdminTokenError) as exc_info:
            service.verify_token(presented)

    assert configured not in str(exc_info.value)
    if presented:
        assert presented not in str(exc_info.value)
    assert caplog.records == []


@pytest.mark.parametrize(
    "configured",
    [
        None,
        SecretStr(""),
        SecretStr("   "),
        SecretStr("\t\n"),
    ],
)
def test_admin_auth_service_fails_closed_when_unconfigured_or_blank(
    configured: SecretStr | None,
    caplog: pytest.LogCaptureFixture,
) -> None:
    service = AdminAuthService(configured)

    with caplog.at_level(logging.DEBUG):
        for candidate in (None, "", "   ", "anything"):
            with pytest.raises(InvalidAdminTokenError):
                service.verify_token(candidate)

    assert caplog.records == []


def test_settings_loads_admin_token_from_env_file_and_masks_secret(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("ADMIN_TOKEN", raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text("ADMIN_TOKEN=dotenv-secret-token-999\n", encoding="utf-8")

    settings = Settings(_env_file=env_file)

    assert settings.admin_token is not None
    assert settings.admin_token.get_secret_value() == "dotenv-secret-token-999"
    assert "dotenv-secret-token-999" not in repr(settings)
    assert "dotenv-secret-token-999" not in str(settings)


def test_settings_defaults_admin_token_to_none_when_omitted(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("ADMIN_TOKEN", raising=False)
    empty_env = tmp_path / ".env"
    empty_env.write_text("", encoding="utf-8")

    settings = Settings(_env_file=empty_env)

    assert settings.admin_token is None
