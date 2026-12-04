"""Sistema (roles, paso 5a): consumo de los servicios y estado del sistema.

Las dos rutas piden ``view_system``, que solo tiene el superadmin.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from core.db_session import DbSession
from modules.security.dependencies import require_permission
from modules.security.entities.permission import PermissionCode
from modules.system.collector import collector
from modules.system.dtos import SystemStatusResponse, UsageResponse
from modules.system.status_service import SystemStatusService
from modules.system.usage_service import DEFAULT_RANGE, RANGES, UsageService

_VIEW = [Depends(require_permission(PermissionCode.VIEW_SYSTEM))]
_RANGE_PATTERN = "^(" + "|".join(RANGES) + ")$"

router = APIRouter(prefix="/system", tags=["system"])


@router.get("/usage", response_model=UsageResponse, dependencies=_VIEW)
def read_usage(
    db: DbSession,
    range: Annotated[str, Query(pattern=_RANGE_PATTERN)] = DEFAULT_RANGE,
) -> UsageResponse:
    """Consumo por servicio, ruta, rol y hora. Primero guarda lo pendiente."""
    collector.flush(db)
    return UsageService(db).usage(range)


@router.get("/status", response_model=SystemStatusResponse, dependencies=_VIEW)
def read_status(db: DbSession) -> SystemStatusResponse:
    return SystemStatusService(db).status()
