import re
import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class IdentityRead(BaseModel):
    id: uuid.UUID
    registration_status: Literal["guest", "registered"]
    email: str | None = None
    is_suspended: bool
    created_at: datetime
    updated_at: datetime


class SessionBootstrapResponse(BaseModel):
    session_token: str
    identity: IdentityRead


class RegistrationRequest(BaseModel):
    email: str = Field(..., max_length=320)

    @model_validator(mode="after")
    def normalize_email(self) -> "RegistrationRequest":
        normalized = self.email.strip().lower()
        if not EMAIL_PATTERN.fullmatch(normalized):
            raise ValueError("email must be a valid address")
        self.email = normalized
        return self


class CheckoutStateWrite(BaseModel):
    state: dict[str, Any]


class CheckoutStateRead(BaseModel):
    state: dict[str, Any]
    updated_at: datetime


class PurchaseHistoryCreate(BaseModel):
    summary: str = Field(..., min_length=1, max_length=255)


class PurchaseHistoryEntry(BaseModel):
    id: uuid.UUID
    summary: str
    created_at: datetime
