"""Consumo de la API, acumulado por hora.

Una fila por hora, ruta (la plantilla, como ``/courses/{course_id}``), método
y rol de quien hizo la petición. El middleware suma en memoria y guarda cada
minuto (ver ``collector.py``); así no se escribe en la base en cada petición.

Los tiempos se guardan como suma, máximo y un histograma por rangos
(``le_100`` … ``gt_5000``, en milisegundos). Con el histograma se calcula el
p95 de cualquier rango de horas sin guardar cada petición.
"""

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Float, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from core.orm import Base

ANONYMOUS_ROLE = "anonimo"
"""Rol de las peticiones sin sesión (login, código de contraseña, salud)."""


class ServiceMetric(Base):
    __tablename__ = "service_metrics"
    __table_args__ = (
        UniqueConstraint("hour", "method", "route", "role", name="uq_service_metrics_key"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    hour: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    """Inicio de la hora, en UTC."""
    service: Mapped[str] = mapped_column(String(40), nullable=False)
    method: Mapped[str] = mapped_column(String(8), nullable=False)
    route: Mapped[str] = mapped_column(String(200), nullable=False)
    role: Mapped[str] = mapped_column(String(50), nullable=False)
    requests: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    client_errors: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    """Respuestas 4xx (datos inválidos, sin permiso…)."""
    server_errors: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    """Respuestas 5xx: fallas del servicio."""
    total_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    max_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    bytes_sent: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    le_100: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    le_250: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    le_500: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    le_1000: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    le_2000: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    le_5000: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    gt_5000: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
