"""Respuestas de Sistema → Consumo de servicios y Estado del sistema.

Las fechas van en UTC con zona (``…Z``); el front las muestra en hora local.
"""

from datetime import datetime

from pydantic import BaseModel


class Thresholds(BaseModel):
    slow_p95_ms: int
    server_error_rate: float


class UsageTotals(BaseModel):
    requests: int
    avg_ms: float | None
    server_errors: int
    client_errors: int
    server_error_rate: float
    bytes_sent: int


class ServiceUsage(BaseModel):
    key: str
    label: str
    requests: int
    share: float
    """Parte del total de peticiones del rango (0 a 1)."""
    avg_ms: float | None
    p95_ms: int | None
    """Límite del rango donde cae el p95; ``None`` = más de 5 s."""
    p95_label: str
    max_ms: float
    server_errors: int
    client_errors: int
    server_error_rate: float
    bytes_sent: int
    needs_support: bool
    reasons: list[str]


class TimelinePoint(BaseModel):
    start: datetime
    requests: int
    server_errors: int
    avg_ms: float | None


class RouteUsage(BaseModel):
    method: str
    route: str
    service: str
    requests: int
    avg_ms: float
    max_ms: float
    p95_label: str
    server_errors: int


class RoleUsage(BaseModel):
    role: str
    label: str
    requests: int
    share: float


class UsageResponse(BaseModel):
    range: str
    since: datetime
    generated_at: datetime
    granularity: str
    """``hour`` (24 horas y 7 días) o ``day`` (30 y 90 días)."""
    thresholds: Thresholds
    totals: UsageTotals
    slowest_service: str | None
    """Etiqueta del servicio con el p95 más alto."""
    services: list[ServiceUsage]
    timeline: list[TimelinePoint]
    slow_routes: list[RouteUsage]
    roles: list[RoleUsage]


class ApiProcessStatus(BaseModel):
    started_at: datetime
    uptime_seconds: int
    pid: int
    python_version: str
    memory_mb: float
    cpu_percent: float
    threads: int


class HostStatus(BaseModel):
    cpu_percent: float
    cpu_count: int
    memory_total_mb: float
    memory_used_percent: float
    disk_total_gb: float
    disk_free_gb: float
    disk_used_percent: float


class TableSize(BaseModel):
    name: str
    rows: int
    size_mb: float


class DatabaseStatus(BaseModel):
    ok: bool
    engine: str
    version: str | None
    response_ms: float | None
    connections: int | None
    max_connections: int | None
    size_mb: float | None
    pool_size: int | None
    pool_in_use: int | None
    tables: list[TableSize]
    error: str | None = None


class CacheStatus(BaseModel):
    entries: int
    max_entries: int
    hits: int
    misses: int
    hit_rate: float | None


class MailStatus(BaseModel):
    mode: str
    """``smtp`` o ``outbox`` (sin servidor, los correos se guardan en archivos)."""
    host: str | None
    port: int | None
    reachable: bool | None


class MetricsStatus(BaseModel):
    pending: int
    """Combinaciones de hora, ruta y rol aún en memoria (se guardan cada minuto)."""
    last_flush: datetime
    stored_rows: int
    oldest_hour: datetime | None
    retention_days: int


class SystemStatusResponse(BaseModel):
    generated_at: datetime
    api: ApiProcessStatus
    host: HostStatus
    database: DatabaseStatus
    cache: CacheStatus
    mail: MailStatus
    metrics: MetricsStatus
    warnings: list[str]
    """Lo que conviene revisar (memoria, disco, conexiones, correo…)."""
