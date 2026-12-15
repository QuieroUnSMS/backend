import uuid
from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.identity import SessionCredential


class SqlAlchemySessionCredentialRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, identity_id: uuid.UUID, token_hash: str) -> SessionCredential:
        credential = SessionCredential(identity_id=identity_id, token_hash=token_hash)
        self._session.add(credential)
        self._session.commit()
        self._session.refresh(credential)
        return credential

    def get_by_hash(
        self, token_hash: str, *, touch_last_used: bool = True
    ) -> SessionCredential | None:
        credential = self._session.scalar(
            select(SessionCredential).where(SessionCredential.token_hash == token_hash)
        )
        if credential is not None and touch_last_used and credential.revoked_at is None:
            credential.last_used_at = datetime.now(timezone.utc)
            self._session.commit()
        return credential

    def revoke(self, credential_id: uuid.UUID, when: datetime) -> None:
        self._session.execute(
            update(SessionCredential)
            .where(
                SessionCredential.id == credential_id,
                SessionCredential.revoked_at.is_(None),
            )
            .values(revoked_at=when)
        )
        self._session.commit()
