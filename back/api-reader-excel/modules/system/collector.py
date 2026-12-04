"""Acumulador en memoria del consumo de la API.

El middleware llama a ``record`` en cada petición. ``flush`` suma lo acumulado
en ``service_metrics`` (una fila por hora, ruta, método y rol) y borra lo que
pasa de ``RETENTION_DAYS``. Se guarda cada minuto, y también justo antes de
consultar el consumo, para que la pantalla vea lo último.

Con varios procesos de Uvicorn cada uno tiene su acumulador; todos suman en
las mismas filas.
"""

import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from core.orm import utcnow
from modules.system.catalog import (
    BUCKET_COLUMNS,
    FLUSH_SECONDS,
    RETENTION_DAYS,
    bucket_index,
    service_of,
)
from modules.system.entities import ServiceMetric

logger = logging.getLogger(__name__)

_Key = tuple[datetime, str, str, str]
"""Hora, método, ruta y rol."""


def floor_hour(moment: datetime) -> datetime:
    return moment.replace(minute=0, second=0, microsecond=0)


@dataclass
class Totals:
    requests: int = 0
    client_errors: int = 0
    server_errors: int = 0
    total_ms: float = 0.0
    max_ms: float = 0.0
    bytes_sent: int = 0
    buckets: list[int] = field(default_factory=lambda: [0] * len(BUCKET_COLUMNS))

    def add(self, status: int, elapsed_ms: float, bytes_sent: int) -> None:
        self.requests += 1
        if 400 <= status < 500:
            self.client_errors += 1
        elif status >= 500:
            self.server_errors += 1
        self.total_ms += elapsed_ms
        self.max_ms = max(self.max_ms, elapsed_ms)
        self.bytes_sent += bytes_sent
        self.buckets[bucket_index(elapsed_ms)] += 1

    def merge(self, other: "Totals") -> None:
        self.requests += other.requests
        self.client_errors += other.client_errors
        self.server_errors += other.server_errors
        self.total_ms += other.total_ms
        self.max_ms = max(self.max_ms, other.max_ms)
        self.bytes_sent += other.bytes_sent
        self.buckets = [a + b for a, b in zip(self.buckets, other.buckets)]


class MetricsCollector:
    def __init__(self, clock: Callable[[], datetime] = utcnow) -> None:
        self._clock = clock
        self._pending: dict[_Key, Totals] = {}
        self._lock = threading.Lock()
        self._flushing = threading.Lock()
        self.last_flush: datetime = clock()
        self.last_purge: datetime | None = None

    def record(
        self, method: str, route: str, role: str, status: int, elapsed_ms: float, bytes_sent: int
    ) -> None:
        key = (floor_hour(self._clock()), method, route, role)
        with self._lock:
            self._pending.setdefault(key, Totals()).add(status, elapsed_ms, bytes_sent)

    def pending_keys(self) -> int:
        with self._lock:
            return len(self._pending)

    def flush_due(self) -> bool:
        return self._clock() - self.last_flush >= timedelta(seconds=FLUSH_SECONDS)

    def flush(self, db: Session) -> int:
        """Guarda lo acumulado; devuelve cuántas filas tocó.

        Si la base falla, lo acumulado vuelve a la memoria para el siguiente
        intento.
        """
        with self._flushing:
            with self._lock:
                pending, self._pending = self._pending, {}
            self.last_flush = self._clock()
            try:
                for key, totals in pending.items():
                    self._save(db, key, totals)
                self._purge_if_due(db)
                db.commit()
            except SQLAlchemyError:
                db.rollback()
                with self._lock:
                    for key, totals in pending.items():
                        self._pending.setdefault(key, Totals()).merge(totals)
                logger.exception("No se pudo guardar el consumo de la API.")
                return 0
            return len(pending)

    def flush_in_background(self, session_factory: Callable[[], Session]) -> None:
        """Para el middleware: guarda en otro hilo, sin hacer esperar la respuesta."""
        if self._flushing.locked():
            return
        self.last_flush = self._clock()

        def run() -> None:
            db = session_factory()
            try:
                self.flush(db)
            finally:
                db.close()

        threading.Thread(target=run, name="service-metrics-flush", daemon=True).start()

    @staticmethod
    def _save(db: Session, key: _Key, totals: Totals) -> None:
        hour, method, route, role = key
        row = db.scalar(
            select(ServiceMetric).where(
                ServiceMetric.hour == hour,
                ServiceMetric.method == method,
                ServiceMetric.route == route,
                ServiceMetric.role == role,
            )
        )
        if row is None:
            row = ServiceMetric(
                hour=hour, service=service_of(route), method=method, route=route, role=role,
                requests=0, client_errors=0, server_errors=0, total_ms=0.0, max_ms=0.0,
                bytes_sent=0, **{column: 0 for column in BUCKET_COLUMNS},
            )
            db.add(row)
        row.requests += totals.requests
        row.client_errors += totals.client_errors
        row.server_errors += totals.server_errors
        row.total_ms += totals.total_ms
        row.max_ms = max(row.max_ms, totals.max_ms)
        row.bytes_sent += totals.bytes_sent
        for column, count in zip(BUCKET_COLUMNS, totals.buckets):
            setattr(row, column, getattr(row, column) + count)
        db.flush()

    def _purge_if_due(self, db: Session) -> None:
        now = self._clock()
        if self.last_purge is not None and now - self.last_purge < timedelta(days=1):
            return
        db.execute(
            delete(ServiceMetric).where(
                ServiceMetric.hour < floor_hour(now) - timedelta(days=RETENTION_DAYS)
            )
        )
        self.last_purge = now


collector = MetricsCollector()
"""El acumulador de este proceso."""
