from collections.abc import Generator

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.exceptions import InvalidAdminTokenError, InvalidSessionError
from app.db.session import get_session
from app.repositories.identity_repository import SqlAlchemyIdentityRepository
from app.repositories.session_credential_repository import (
    SqlAlchemySessionCredentialRepository,
)
from app.services.admin_auth_service import AdminAuthService
from app.services.identity_service import IdentityService
from app.services.session_service import SessionService

_bearer = HTTPBearer(auto_error=False)
_admin_bearer = HTTPBearer(
    bearerFormat="opaque",
    scheme_name="adminBearerAuth",
    auto_error=False,
)


def get_db() -> Generator[Session, None, None]:
    yield from get_session()


def get_app_settings() -> Settings:
    return get_settings()


def get_admin_auth_service(
    settings: Settings = Depends(get_app_settings),
) -> AdminAuthService:
    return AdminAuthService(settings.admin_token)


def require_admin_token(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_admin_bearer),
    admin_auth_service: AdminAuthService = Depends(get_admin_auth_service),
) -> None:
    if credentials is None:
        raise InvalidAdminTokenError()
    raw_header = request.headers.get("Authorization", "")
    scheme, sep, raw_token = raw_header.partition(" ")
    if scheme.lower() != "bearer" or not sep:
        raise InvalidAdminTokenError()
    admin_auth_service.verify_token(raw_token)


def get_session_service(db: Session = Depends(get_db)) -> SessionService:
    return SessionService(
        SqlAlchemyIdentityRepository(db),
        SqlAlchemySessionCredentialRepository(db),
    )


def get_identity_service(db: Session = Depends(get_db)) -> IdentityService:
    return IdentityService(SqlAlchemyIdentityRepository(db))


def get_current_identity(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    session_service: SessionService = Depends(get_session_service),
):
    if credentials is None:
        raise InvalidSessionError()
    return session_service.resolve(credentials.credentials)
