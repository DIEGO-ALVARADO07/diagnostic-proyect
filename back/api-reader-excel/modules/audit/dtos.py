"""Respuestas de Sistema → Auditoría.

Las fechas van en UTC con zona (``…Z``); el front las muestra en hora local.
"""

from datetime import datetime

from pydantic import BaseModel


class AuditChange(BaseModel):
    field: str
    before: str
    after: str


class AuditFact(BaseModel):
    field: str
    value: str


class AuditEventResponse(BaseModel):
    id: int
    occurred_at: datetime
    actor_id: int | None
    actor_name: str | None
    actor_role: str | None
    actor_role_label: str | None
    action: str
    action_label: str
    module: str
    module_label: str
    target_type: str | None
    target_id: str | None
    target_label: str | None
    success: bool
    changes: list[AuditChange]
    info: list[AuditFact]
    ip: str | None
    browser: str | None
    """Resumen del navegador ("Chrome en Windows")."""
    user_agent: str | None


class AuditListResponse(BaseModel):
    items: list[AuditEventResponse]
    total: int
    offset: int
    limit: int


class AuditOption(BaseModel):
    key: str
    label: str


class AuditModuleOption(AuditOption):
    actions: list[AuditOption]


class AuditActorOption(BaseModel):
    id: int | None
    """``None``: acciones sin sesión (intentos fallidos con un usuario que no existe)."""
    name: str
    events: int


class FailedLoginBurst(BaseModel):
    kind: str
    """``username`` o ``ip``."""
    value: str
    attempts: int
    first_at: datetime
    last_at: datetime


class MostActiveActor(BaseModel):
    name: str
    events: int


class AuditSummaryResponse(BaseModel):
    events_24h: int
    failed_24h: int
    failed_logins_24h: int
    most_active_7d: MostActiveActor | None
    bursts: list[FailedLoginBurst]
    """Usuarios o IP con muchos intentos fallidos seguidos en las últimas 24 h."""
    burst_attempts: int
    burst_window_minutes: int
    modules: list[AuditModuleOption]
    actors: list[AuditActorOption]
    retention_days: int
    oldest_at: datetime | None
    generated_at: datetime
