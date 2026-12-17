from fastapi import APIRouter, Depends

from app.api.dependencies import require_admin_token
from app.schemas.admin import AdminStatusRead

router = APIRouter(
    prefix="/admin",
    tags=["admin"],
    dependencies=[Depends(require_admin_token)],
)


@router.get(
    "/status",
    operation_id="getAdminStatus",
    summary="Verify administrative access and operational readiness",
    response_model=AdminStatusRead,
    responses={
        401: {
            "description": "Missing, invalid, malformed, retired, or unconfigured administrative token",
        }
    },
)
def get_admin_status() -> AdminStatusRead:
    return AdminStatusRead(status="ok")
