from fastapi import APIRouter, Depends

from app.api.dependencies import get_current_identity, get_identity_service
from app.api.routes.session import to_identity_read
from app.models.identity import Identity
from app.schemas.identity import (
    CheckoutStateRead,
    CheckoutStateWrite,
    IdentityRead,
    RegistrationRequest,
)
from app.services.identity_service import IdentityService

router = APIRouter(prefix="/me", tags=["identity"])


@router.get("", response_model=IdentityRead)
def get_me(identity: Identity = Depends(get_current_identity)) -> IdentityRead:
    return to_identity_read(identity)


@router.post("/registration", response_model=IdentityRead)
def register(
    payload: RegistrationRequest,
    identity: Identity = Depends(get_current_identity),
    service: IdentityService = Depends(get_identity_service),
) -> IdentityRead:
    updated = service.register(identity, email=payload.email)
    return to_identity_read(updated)


@router.get("/checkout-state", response_model=CheckoutStateRead)
def get_checkout(
    identity: Identity = Depends(get_current_identity),
    service: IdentityService = Depends(get_identity_service),
) -> CheckoutStateRead:
    state, updated_at = service.get_checkout(identity)
    return CheckoutStateRead(state=state, updated_at=updated_at)


@router.put("/checkout-state", response_model=CheckoutStateRead)
def put_checkout(
    payload: CheckoutStateWrite,
    identity: Identity = Depends(get_current_identity),
    service: IdentityService = Depends(get_identity_service),
) -> CheckoutStateRead:
    row = service.put_checkout(identity, payload.state)
    return CheckoutStateRead(state=dict(row.state), updated_at=row.updated_at)
