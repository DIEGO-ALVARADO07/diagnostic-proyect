"""Auditoría (roles, paso 5b): quién hizo qué.

Las dos rutas piden ``view_audit``, que solo tiene el superadmin.
"""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from core.db_session import DbSession
from modules.audit.catalog import ACTIONS, MODULES, PAGE_SIZE
from modules.audit.dtos import AuditListResponse, AuditSummaryResponse
from modules.audit.service import NO_ACCOUNT, AuditService
from modules.security.dependencies import require_permission
from modules.security.entities.permission import PermissionCode

_VIEW = [Depends(require_permission(PermissionCode.VIEW_AUDIT))]
_MODULE_PATTERN = "^(" + "|".join(MODULES) + ")$"
_ACTION_PATTERN = "^(" + "|".join(code.replace(".", r"\.") for code in ACTIONS) + ")$"

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("", response_model=AuditListResponse, dependencies=_VIEW)
def list_audit_events(
    db: DbSession,
    since: datetime | None = None,
    until: datetime | None = None,
    actor: Annotated[str | None, Query(pattern=f"^([0-9]+|{NO_ACCOUNT})$")] = None,
    module: Annotated[str | None, Query(pattern=_MODULE_PATTERN)] = None,
    action: Annotated[str | None, Query(pattern=_ACTION_PATTERN)] = None,
    failed_only: bool = False,
    q: Annotated[str | None, Query(max_length=100)] = None,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = PAGE_SIZE,
) -> AuditListResponse:
    """Acciones, de la más reciente a la más antigua. ``since``/``until`` en ISO 8601."""
    return AuditService(db).list_events(
        since=since, until=until, actor=actor, module=module, action=action,
        failed_only=failed_only, text=q, offset=offset, limit=limit,
    )


@router.get("/summary", response_model=AuditSummaryResponse, dependencies=_VIEW)
def read_audit_summary(db: DbSession) -> AuditSummaryResponse:
    """Recuadros, intentos fallidos seguidos y las opciones de los filtros."""
    return AuditService(db).summary()
