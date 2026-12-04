"""Estado del sistema en este momento: proceso de la API, servidor, base de
datos, caché del dashboard, correo y el propio registro de consumo.

Todo es de solo lectura. Con MySQL se leen las conexiones y el tamaño de cada
tabla (``information_schema``); con otra base (las pruebas usan SQLite) esos
datos quedan vacíos.
"""

import os
import platform
import socket
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import psutil
from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from core.orm import utcnow
from modules.excel.services.dashboard_cache import cache_stats
from modules.system.catalog import RETENTION_DAYS
from modules.system.collector import MetricsCollector, collector as default_collector
from modules.system.dtos import (
    ApiProcessStatus,
    CacheStatus,
    DatabaseStatus,
    HostStatus,
    MailStatus,
    MetricsStatus,
    SystemStatusResponse,
    TableSize,
)
from modules.system.entities import ServiceMetric

STARTED_AT = utcnow()
"""Cuándo arrancó este proceso de la API (al cargar el módulo)."""
CPU_SAMPLE_SECONDS = 0.25
TOP_TABLES = 10
MB = 1024 * 1024
GB = 1024 * MB

# Avisos de "Estado del sistema".
HIGH_CPU_PERCENT = 85
HIGH_MEMORY_PERCENT = 90
LOW_DISK_PERCENT = 10
HIGH_CONNECTIONS_SHARE = 0.8
SLOW_DATABASE_MS = 500


def _utc(moment: datetime) -> datetime:
    return moment.replace(tzinfo=timezone.utc)


def _mb(value: float) -> float:
    return round(value / MB, 1)


class SystemStatusService:
    def __init__(
        self,
        db: Session,
        collector: MetricsCollector | None = None,
        mail_settings: Any = None,
    ) -> None:
        self.db = db
        self.collector = collector or default_collector
        self._mail_settings = mail_settings

    def status(self) -> SystemStatusResponse:
        api, host = self._process_and_host()
        database = self._database()
        cache = self._cache()
        mail = self._mail()
        metrics = self._metrics()
        return SystemStatusResponse(
            generated_at=_utc(utcnow()),
            api=api,
            host=host,
            database=database,
            cache=cache,
            mail=mail,
            metrics=metrics,
            warnings=self._warnings(host, database, mail),
        )

    # --- Proceso y servidor ------------------------------------------------

    @staticmethod
    def _process_and_host() -> tuple[ApiProcessStatus, HostStatus]:
        process = psutil.Process(os.getpid())
        process.cpu_percent(None)
        psutil.cpu_percent(None)
        time.sleep(CPU_SAMPLE_SECONDS)
        cpu_count = psutil.cpu_count() or 1
        process_cpu = process.cpu_percent(None) / cpu_count
        host_cpu = psutil.cpu_percent(None)
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage(Path(__file__).anchor or "/")
        now = utcnow()
        api = ApiProcessStatus(
            started_at=_utc(STARTED_AT),
            uptime_seconds=int((now - STARTED_AT).total_seconds()),
            pid=process.pid,
            python_version=platform.python_version(),
            memory_mb=_mb(process.memory_info().rss),
            cpu_percent=round(process_cpu, 1),
            threads=process.num_threads(),
        )
        host = HostStatus(
            cpu_percent=round(host_cpu, 1),
            cpu_count=cpu_count,
            memory_total_mb=_mb(memory.total),
            memory_used_percent=round(memory.percent, 1),
            disk_total_gb=round(disk.total / GB, 1),
            disk_free_gb=round(disk.free / GB, 1),
            disk_used_percent=round(disk.percent, 1),
        )
        return api, host

    # --- Base de datos -----------------------------------------------------

    def _database(self) -> DatabaseStatus:
        bind = self.db.get_bind()
        dialect = bind.dialect.name
        pool = bind.pool
        # QueuePool (MySQL) tiene size() y checkedout(); otros pools no.
        pool_size = pool.size() if callable(getattr(pool, "size", None)) else None
        pool_in_use = pool.checkedout() if callable(getattr(pool, "checkedout", None)) else None
        try:
            started = time.perf_counter()
            self.db.execute(text("SELECT 1"))
            response_ms = round((time.perf_counter() - started) * 1000, 1)
            if dialect != "mysql":
                return DatabaseStatus(
                    ok=True, engine=dialect, version=None, response_ms=response_ms,
                    connections=None, max_connections=None, size_mb=None,
                    pool_size=pool_size, pool_in_use=pool_in_use, tables=[],
                )
            version = self.db.execute(text("SELECT VERSION()")).scalar()
            connections = self._mysql_number("SHOW STATUS LIKE 'Threads_connected'")
            max_connections = self._mysql_number("SHOW VARIABLES LIKE 'max_connections'")
            rows = self.db.execute(
                text(
                    "SELECT TABLE_NAME, COALESCE(TABLE_ROWS, 0),"
                    " COALESCE(DATA_LENGTH, 0) + COALESCE(INDEX_LENGTH, 0)"
                    " FROM information_schema.TABLES WHERE TABLE_SCHEMA = DATABASE()"
                )
            ).all()
        except SQLAlchemyError as error:
            self.db.rollback()
            return DatabaseStatus(
                ok=False, engine=dialect, version=None, response_ms=None,
                connections=None, max_connections=None, size_mb=None,
                pool_size=pool_size, pool_in_use=pool_in_use, tables=[],
                error=str(error.orig if hasattr(error, "orig") else error)[:200],
            )
        tables = sorted(
            (TableSize(name=name, rows=int(count), size_mb=_mb(size)) for name, count, size in rows),
            key=lambda table: (-table.size_mb, table.name),
        )
        return DatabaseStatus(
            ok=True,
            engine=dialect,
            version=str(version) if version else None,
            response_ms=response_ms,
            connections=connections,
            max_connections=max_connections,
            size_mb=round(sum(table.size_mb for table in tables), 1),
            pool_size=pool_size,
            pool_in_use=pool_in_use,
            tables=tables[:TOP_TABLES],
        )

    def _mysql_number(self, statement: str) -> int | None:
        row = self.db.execute(text(statement)).first()
        try:
            return int(row[1]) if row else None
        except (TypeError, ValueError):
            return None

    # --- Caché, correo y consumo -------------------------------------------

    @staticmethod
    def _cache() -> CacheStatus:
        stats = cache_stats()
        lookups = stats["hits"] + stats["misses"]
        return CacheStatus(
            **stats,
            hit_rate=round(stats["hits"] / lookups, 4) if lookups else None,
        )

    def _mail(self) -> MailStatus:
        settings = self._mail_settings
        if settings is None:
            from core.config import settings
        host = getattr(settings, "SMTP_HOST", None)
        if not host:
            return MailStatus(mode="outbox", host=None, port=None, reachable=None)
        port = int(getattr(settings, "SMTP_PORT", 25))
        try:
            with socket.create_connection((host, port), timeout=1):
                reachable = True
        except OSError:
            reachable = False
        return MailStatus(mode="smtp", host=host, port=port, reachable=reachable)

    def _metrics(self) -> MetricsStatus:
        stored, oldest = self.db.execute(
            select(func.count(ServiceMetric.id), func.min(ServiceMetric.hour))
        ).one()
        return MetricsStatus(
            pending=self.collector.pending_keys(),
            last_flush=_utc(self.collector.last_flush),
            stored_rows=int(stored or 0),
            oldest_hour=_utc(oldest) if oldest else None,
            retention_days=RETENTION_DAYS,
        )

    # --- Avisos ------------------------------------------------------------

    @staticmethod
    def _warnings(host: HostStatus, database: DatabaseStatus, mail: MailStatus) -> list[str]:
        warnings: list[str] = []
        if host.cpu_percent >= HIGH_CPU_PERCENT:
            warnings.append(f"El procesador del servidor está al {host.cpu_percent:.0f} %.")
        if host.memory_used_percent >= HIGH_MEMORY_PERCENT:
            warnings.append(
                f"La memoria del servidor está al {host.memory_used_percent:.0f} %."
            )
        if 100 - host.disk_used_percent <= LOW_DISK_PERCENT:
            warnings.append(f"Queda poco disco: {host.disk_free_gb:.1f} GB libres.")
        if not database.ok:
            warnings.append("La base de datos no responde.")
        else:
            if database.response_ms is not None and database.response_ms >= SLOW_DATABASE_MS:
                warnings.append(
                    f"La base de datos tarda en responder ({database.response_ms:.0f} ms)."
                )
            if (
                database.connections is not None
                and database.max_connections
                and database.connections >= HIGH_CONNECTIONS_SHARE * database.max_connections
            ):
                warnings.append(
                    f"MySQL tiene {database.connections} de {database.max_connections} conexiones en uso."
                )
        if mail.mode == "smtp" and mail.reachable is False:
            warnings.append(
                f"El servidor de correo ({mail.host}:{mail.port}) no responde: "
                "los códigos de contraseña no llegarán."
            )
        if mail.mode == "outbox":
            warnings.append(
                "No hay servidor de correo configurado: los correos se guardan en archivos (outbox)."
            )
        return warnings
