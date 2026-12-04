"""Consumo de servicios: resumen de ``service_metrics`` en un rango de tiempo.

- **Rangos:** últimas 24 horas y 7 días (por hora), 30 y 90 días (por día).
- **p95:** con el histograma, el límite del rango donde cae el 95 % de las
  peticiones ("≤ 500 ms", "> 5 s").
- **Necesita apoyo:** el p95 pasa de ``SLOW_P95_MS`` o los errores 5xx pasan
  de ``SERVER_ERROR_RATE``.
"""

from collections import defaultdict
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.orm import utcnow
from modules.security.entities.role import Role
from modules.system.catalog import (
    BUCKET_COLUMNS,
    SERVER_ERROR_RATE,
    SERVICES,
    SLOW_P95_MS,
    bound_label,
    percentile_bound,
    service_of,
)
from modules.system.collector import Totals, floor_hour
from modules.system.dtos import (
    RoleUsage,
    RouteUsage,
    ServiceUsage,
    Thresholds,
    TimelinePoint,
    UsageResponse,
    UsageTotals,
)
from modules.system.entities import ANONYMOUS_ROLE, ServiceMetric

RANGES: dict[str, tuple[timedelta, str]] = {
    "24h": (timedelta(hours=24), "hour"),
    "7d": (timedelta(days=7), "hour"),
    "30d": (timedelta(days=30), "day"),
    "90d": (timedelta(days=90), "day"),
}
DEFAULT_RANGE = "24h"
SLOW_ROUTES = 10


def _utc(moment: datetime) -> datetime:
    return moment.replace(tzinfo=timezone.utc)


def _totals(row: ServiceMetric) -> Totals:
    return Totals(
        requests=row.requests,
        client_errors=row.client_errors,
        server_errors=row.server_errors,
        total_ms=row.total_ms,
        max_ms=row.max_ms,
        bytes_sent=row.bytes_sent,
        buckets=[getattr(row, column) for column in BUCKET_COLUMNS],
    )


def _avg(totals: Totals) -> float | None:
    return round(totals.total_ms / totals.requests, 1) if totals.requests else None


def _rate(part: int, whole: int) -> float:
    return round(part / whole, 4) if whole else 0.0


def _reasons(totals: Totals) -> list[str]:
    reasons: list[str] = []
    bound = percentile_bound(totals.buckets)
    if totals.requests and (bound is None or bound > SLOW_P95_MS):
        reasons.append(f"Lento: el 95 % de sus peticiones tarda hasta {bound_label(bound)}.")
    rate = _rate(totals.server_errors, totals.requests)
    if rate > SERVER_ERROR_RATE:
        reasons.append(f"Errores: {rate * 100:.1f} % de sus peticiones falló (5xx).")
    return reasons


class UsageService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def usage(self, range_key: str = DEFAULT_RANGE, now: datetime | None = None) -> UsageResponse:
        span, granularity = RANGES[range_key]
        now = now or utcnow()
        if granularity == "day":
            since = floor_hour(now).replace(hour=0) - span + timedelta(days=1)
        else:
            since = floor_hour(now) - span + timedelta(hours=1)
        rows = list(
            self.db.scalars(select(ServiceMetric).where(ServiceMetric.hour >= since))
        )

        overall = Totals()
        by_service: dict[str, Totals] = defaultdict(Totals)
        by_route: dict[tuple[str, str], Totals] = defaultdict(Totals)
        by_role: dict[str, int] = defaultdict(int)
        by_slot: dict[datetime, Totals] = defaultdict(Totals)
        for row in rows:
            totals = _totals(row)
            overall.merge(totals)
            by_service[row.service].merge(totals)
            by_route[(row.method, row.route)].merge(totals)
            by_role[row.role] += row.requests
            slot = row.hour.replace(hour=0) if granularity == "day" else row.hour
            by_slot[slot].merge(totals)

        services = [
            self._service(key, by_service[key], overall.requests)
            for key in SERVICES
            if by_service[key].requests
        ]
        services.sort(key=lambda item: (-item.requests, item.label))
        slowest = max(
            services,
            key=lambda item: (item.p95_ms is None, item.p95_ms or 0, item.avg_ms or 0),
            default=None,
        )
        return UsageResponse(
            range=range_key,
            since=_utc(since),
            generated_at=_utc(now),
            granularity=granularity,
            thresholds=Thresholds(slow_p95_ms=SLOW_P95_MS, server_error_rate=SERVER_ERROR_RATE),
            totals=UsageTotals(
                requests=overall.requests,
                avg_ms=_avg(overall),
                server_errors=overall.server_errors,
                client_errors=overall.client_errors,
                server_error_rate=_rate(overall.server_errors, overall.requests),
                bytes_sent=overall.bytes_sent,
            ),
            slowest_service=slowest.label if slowest else None,
            services=services,
            timeline=self._timeline(since, now, granularity, by_slot),
            slow_routes=self._slow_routes(by_route),
            roles=self._roles(by_role, overall.requests),
        )

    @staticmethod
    def _service(key: str, totals: Totals, total_requests: int) -> ServiceUsage:
        bound = percentile_bound(totals.buckets)
        reasons = _reasons(totals)
        return ServiceUsage(
            key=key,
            label=SERVICES[key],
            requests=totals.requests,
            share=_rate(totals.requests, total_requests),
            avg_ms=_avg(totals),
            p95_ms=bound,
            p95_label=bound_label(bound),
            max_ms=round(totals.max_ms, 1),
            server_errors=totals.server_errors,
            client_errors=totals.client_errors,
            server_error_rate=_rate(totals.server_errors, totals.requests),
            bytes_sent=totals.bytes_sent,
            needs_support=bool(reasons),
            reasons=reasons,
        )

    @staticmethod
    def _timeline(
        since: datetime, now: datetime, granularity: str, by_slot: dict[datetime, Totals]
    ) -> list[TimelinePoint]:
        step = timedelta(days=1) if granularity == "day" else timedelta(hours=1)
        points: list[TimelinePoint] = []
        slot = since
        while slot <= now:
            totals = by_slot.get(slot, Totals())
            points.append(
                TimelinePoint(
                    start=_utc(slot),
                    requests=totals.requests,
                    server_errors=totals.server_errors,
                    avg_ms=_avg(totals),
                )
            )
            slot += step
        return points

    @staticmethod
    def _slow_routes(by_route: dict[tuple[str, str], Totals]) -> list[RouteUsage]:
        ranked = sorted(
            by_route.items(),
            key=lambda item: item[1].total_ms / item[1].requests,
            reverse=True,
        )
        return [
            RouteUsage(
                method=method,
                route=route,
                service=SERVICES[service_of(route)],
                requests=totals.requests,
                avg_ms=_avg(totals) or 0.0,
                max_ms=round(totals.max_ms, 1),
                p95_label=bound_label(percentile_bound(totals.buckets)),
                server_errors=totals.server_errors,
            )
            for (method, route), totals in ranked[:SLOW_ROUTES]
            if totals.requests
        ]

    def _roles(self, by_role: dict[str, int], total_requests: int) -> list[RoleUsage]:
        names = dict(self.db.execute(select(Role.code, Role.name)).all())
        names[ANONYMOUS_ROLE] = "Sin sesión (login, contraseña, salud)"
        roles = [
            RoleUsage(
                role=role,
                label=names.get(role, role),
                requests=requests,
                share=_rate(requests, total_requests),
            )
            for role, requests in by_role.items()
            if requests
        ]
        return sorted(roles, key=lambda item: (-item.requests, item.label))
