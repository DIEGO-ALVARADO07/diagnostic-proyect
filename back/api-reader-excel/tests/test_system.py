"""Roles, paso 5a: consumo de los servicios y estado del sistema."""

import asyncio
import unittest
from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import Depends, FastAPI, HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError

from modules.security.catalog import SYSTEM_ROLES
from modules.security.entities.permission import PermissionCode
from modules.security.entities.role import RoleCode
from modules.system.catalog import (
    UNKNOWN_ROUTE,
    bound_label,
    percentile_bound,
    service_of,
)
from modules.system.collector import MetricsCollector
from modules.system.entities import ANONYMOUS_ROLE, ServiceMetric
from modules.system.middleware import MetricsMiddleware
from modules.system.status_service import SystemStatusService
from modules.system.usage_service import UsageService
from tests.support import find_route, required_access, security_database

NOW = datetime(2026, 12, 4, 15, 30)


class Clock:
    def __init__(self, moment: datetime = NOW) -> None:
        self.moment = moment

    def __call__(self) -> datetime:
        return self.moment


def _row(hour: datetime, route: str, role: str = "superadmin", **values) -> ServiceMetric:
    defaults = dict(
        method="GET", requests=0, client_errors=0, server_errors=0, total_ms=0.0,
        max_ms=0.0, bytes_sent=0, le_100=0, le_250=0, le_500=0, le_1000=0,
        le_2000=0, le_5000=0, gt_5000=0,
    )
    defaults.update(values)
    return ServiceMetric(hour=hour, service=service_of(route), route=route, role=role, **defaults)


class CatalogTests(unittest.TestCase):
    def test_routes_fall_in_their_service(self) -> None:
        cases = {
            "/auth/login": "auth",
            "/users/{user_id}/password/code": "auth",
            "/users/me": "security",
            "/faculties/{faculty_id}": "security",
            "/excel/dashboard/compare": "results",
            "/excel/dashboard/{import_id}/results": "results",
            "/excel/dashboard/import": "imports",
            "/excel/dashboard/imports/{import_id}/restore": "imports",
            "/excel/dashboard/trace/students": "trace",
            "/excel/dashboard/progress/{program_id}": "trace",
            "/excel/dashboard/students": "students",
            "/courses/{course_id}/enroll": "courses",
            "/enrollment/import": "enrollment",
            "/system/usage": "system",
            "/health": "system",
            UNKNOWN_ROUTE: "other",
        }
        for route, service in cases.items():
            with self.subTest(route=route):
                self.assertEqual(service_of(route), service)

    def test_p95_comes_from_the_histogram(self) -> None:
        self.assertEqual(percentile_bound([100, 0, 0, 0, 0, 0, 0]), 100)
        # 94 rápidas y 6 de más de 2 s: el 95 % llega hasta 5 s.
        self.assertEqual(percentile_bound([94, 0, 0, 0, 0, 6, 0]), 5000)
        self.assertIsNone(percentile_bound([90, 0, 0, 0, 0, 0, 10]))
        self.assertEqual(bound_label(250), "≤ 250 ms")
        self.assertEqual(bound_label(2000), "≤ 2 s")
        self.assertEqual(bound_label(None), "> 5 s")


class CollectorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine, self.db = security_database()
        self.clock = Clock()
        self.collector = MetricsCollector(clock=self.clock)

    def tearDown(self) -> None:
        self.db.close()
        self.engine.dispose()

    def _rows(self) -> list[ServiceMetric]:
        return list(self.db.scalars(select(ServiceMetric).order_by(ServiceMetric.id)))

    def test_flush_adds_up_by_hour_route_and_role(self) -> None:
        record = self.collector.record
        record("GET", "/courses", "directivo", 200, 80, 1000)
        record("GET", "/courses", "directivo", 404, 300, 50)
        record("GET", "/courses", "directivo", 500, 6000, 10)
        record("GET", "/courses", "superadmin", 200, 40, 20)
        self.assertEqual(self.collector.pending_keys(), 2)

        self.assertEqual(self.collector.flush(self.db), 2)
        self.assertEqual(self.collector.pending_keys(), 0)
        directivo, superadmin = self._rows()
        self.assertEqual(directivo.hour, datetime(2026, 12, 4, 15))
        self.assertEqual(directivo.service, "courses")
        self.assertEqual(directivo.requests, 3)
        self.assertEqual(directivo.client_errors, 1)
        self.assertEqual(directivo.server_errors, 1)
        self.assertEqual(directivo.max_ms, 6000)
        self.assertEqual(directivo.bytes_sent, 1060)
        self.assertEqual((directivo.le_100, directivo.le_500, directivo.gt_5000), (1, 1, 1))
        self.assertEqual(superadmin.requests, 1)

        # Otro guardado en la misma hora suma en la misma fila.
        record("GET", "/courses", "directivo", 200, 90, 5)
        self.collector.flush(self.db)
        self.assertEqual(self._rows()[0].requests, 4)

        # Una hora nueva es otra fila.
        self.clock.moment = NOW + timedelta(hours=1)
        record("GET", "/courses", "directivo", 200, 90, 5)
        self.collector.flush(self.db)
        self.assertEqual(len(self._rows()), 3)

    def test_old_rows_are_purged_once_a_day(self) -> None:
        self.db.add(_row(NOW - timedelta(days=91), "/courses", requests=1))
        self.db.add(_row(NOW - timedelta(days=89), "/courses", requests=1))
        self.db.commit()
        self.collector.flush(self.db)
        self.assertEqual(len(self._rows()), 1)

    def test_failed_flush_keeps_the_data_for_the_next_try(self) -> None:
        self.collector.record("GET", "/courses", "directivo", 200, 80, 10)
        with patch.object(self.collector, "_save", side_effect=SQLAlchemyError("caída")):
            with self.assertLogs("modules.system.collector", "ERROR"):
                self.assertEqual(self.collector.flush(self.db), 0)
        self.assertEqual(self.collector.pending_keys(), 1)
        self.collector.flush(self.db)
        self.assertEqual(self._rows()[0].requests, 1)

    def test_flush_is_due_every_minute(self) -> None:
        self.assertFalse(self.collector.flush_due())
        self.clock.moment = NOW + timedelta(seconds=60)
        self.assertTrue(self.collector.flush_due())


def _scope(method: str, path: str) -> dict:
    return {
        "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
        "method": method, "path": path, "raw_path": path.encode(), "root_path": "",
        "scheme": "http", "query_string": b"", "headers": [],
        "client": ("test", 1), "server": ("test", 80),
    }


async def _call(app, method: str, path: str) -> list[dict]:
    messages: list[dict] = []

    async def receive() -> dict:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: dict) -> None:
        messages.append(message)

    await app(_scope(method, path), receive, send)
    return messages


class MiddlewareTests(unittest.TestCase):
    def setUp(self) -> None:
        self.collector = MetricsCollector(clock=Clock())
        app = FastAPI()

        def as_directivo(request: Request) -> None:
            request.state.account_role = "directivo"

        @app.get("/items/{item_id}", dependencies=[Depends(as_directivo)])
        def read_item(item_id: int) -> dict:
            return {"item": item_id}

        @app.get("/denied")
        def denied() -> None:
            raise HTTPException(status_code=403, detail="No")

        @app.get("/broken")
        def broken() -> None:
            raise RuntimeError("falla")

        app.add_middleware(MetricsMiddleware, collector=self.collector)
        self.app = app

    def _pending(self) -> dict:
        return {key[1:]: totals for key, totals in self.collector._pending.items()}

    def test_records_the_route_template_role_status_and_bytes(self) -> None:
        asyncio.run(_call(self.app, "GET", "/items/7"))
        asyncio.run(_call(self.app, "GET", "/items/8"))
        asyncio.run(_call(self.app, "GET", "/denied"))
        asyncio.run(_call(self.app, "GET", "/nada/por/aqui"))

        pending = self._pending()
        items = pending[("GET", "/items/{item_id}", "directivo")]
        self.assertEqual(items.requests, 2)
        self.assertEqual(items.bytes_sent, len(b'{"item":7}') * 2)
        self.assertEqual(pending[("GET", "/denied", ANONYMOUS_ROLE)].client_errors, 1)
        self.assertEqual(pending[("GET", UNKNOWN_ROUTE, ANONYMOUS_ROLE)].requests, 1)

    def test_an_unhandled_error_counts_as_a_server_error(self) -> None:
        with self.assertRaises(RuntimeError):
            asyncio.run(_call(self.app, "GET", "/broken"))
        self.assertEqual(self._pending()[("GET", "/broken", ANONYMOUS_ROLE)].server_errors, 1)

    def test_the_api_uses_the_middleware(self) -> None:
        from app import app

        self.assertIn(MetricsMiddleware, [item.cls for item in app.user_middleware])


class UsageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine, self.db = security_database()

    def tearDown(self) -> None:
        self.db.close()
        self.engine.dispose()

    def test_summary_by_service_route_role_and_hour(self) -> None:
        hour = datetime(2026, 12, 4, 15)
        self.db.add_all([
            # Cursos: rápido y sin fallas.
            _row(hour, "/courses", "directivo", requests=60, total_ms=3000, max_ms=90,
                 le_100=60, bytes_sent=6000),
            # Importar: lento (más del 5 % pasa de 2 s).
            _row(hour, "/excel/dashboard/import", method="POST", requests=10,
                 total_ms=40000, max_ms=9000, le_1000=5, le_5000=3, gt_5000=2),
            # Estudiantes: rápido, pero falla mucho.
            _row(hour - timedelta(hours=2), "/excel/dashboard/students", ANONYMOUS_ROLE,
                 requests=30, server_errors=3, total_ms=1500, max_ms=80, le_100=30),
            # Fuera del rango de 24 horas.
            _row(hour - timedelta(days=2), "/courses", requests=500, le_100=500),
        ])
        self.db.commit()

        usage = UsageService(self.db).usage("24h", now=NOW)

        self.assertEqual(usage.granularity, "hour")
        self.assertEqual(len(usage.timeline), 24)
        self.assertEqual(usage.timeline[-1].requests, 70)
        self.assertEqual(usage.totals.requests, 100)
        self.assertEqual(usage.totals.server_errors, 3)
        self.assertEqual(usage.totals.server_error_rate, 0.03)

        services = {item.key: item for item in usage.services}
        self.assertEqual([item.key for item in usage.services], ["courses", "students", "imports"])
        self.assertFalse(services["courses"].needs_support)
        self.assertEqual(services["courses"].p95_label, "≤ 100 ms")
        self.assertEqual(services["courses"].share, 0.6)
        self.assertTrue(services["imports"].needs_support)
        self.assertIn("Lento", services["imports"].reasons[0])
        self.assertIsNone(services["imports"].p95_ms)
        self.assertTrue(services["students"].needs_support)
        self.assertIn("Errores", services["students"].reasons[0])
        self.assertEqual(usage.slowest_service, services["imports"].label)

        self.assertEqual(usage.slow_routes[0].route, "/excel/dashboard/import")
        self.assertEqual(usage.slow_routes[0].avg_ms, 4000)
        roles = {item.role: item for item in usage.roles}
        self.assertEqual(roles["directivo"].label, "Directivo")
        self.assertEqual(roles[ANONYMOUS_ROLE].requests, 30)

    def test_long_ranges_are_grouped_by_day(self) -> None:
        self.db.add(_row(datetime(2026, 11, 20, 8), "/courses", requests=4, le_100=4))
        self.db.add(_row(datetime(2026, 11, 20, 18), "/courses", requests=6, le_100=6))
        self.db.commit()

        usage = UsageService(self.db).usage("30d", now=NOW)

        self.assertEqual(usage.granularity, "day")
        self.assertEqual(len(usage.timeline), 30)
        by_day = {point.start.date(): point.requests for point in usage.timeline}
        self.assertEqual(by_day[datetime(2026, 11, 20).date()], 10)

    def test_empty_range(self) -> None:
        usage = UsageService(self.db).usage("7d", now=NOW)
        self.assertEqual(usage.totals.requests, 0)
        self.assertIsNone(usage.totals.avg_ms)
        self.assertEqual(usage.services, [])
        self.assertIsNone(usage.slowest_service)
        self.assertEqual(len(usage.timeline), 24 * 7)


class StatusTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine, self.db = security_database()

    def tearDown(self) -> None:
        self.db.close()
        self.engine.dispose()

    def test_status_reads_process_database_cache_mail_and_metrics(self) -> None:
        self.db.add(_row(datetime(2026, 12, 1, 8), "/courses", requests=1, le_100=1))
        self.db.commit()
        collector = MetricsCollector()
        collector.record("GET", "/courses", "directivo", 200, 10, 1)
        settings = SimpleNamespace(SMTP_HOST=None, SMTP_PORT=25)

        with patch("modules.system.status_service.CPU_SAMPLE_SECONDS", 0):
            status = SystemStatusService(self.db, collector, settings).status()

        self.assertGreater(status.api.memory_mb, 0)
        self.assertGreaterEqual(status.api.uptime_seconds, 0)
        self.assertGreater(status.host.disk_total_gb, 0)
        self.assertTrue(status.database.ok)
        self.assertEqual(status.database.engine, "sqlite")
        self.assertEqual(status.database.tables, [])
        self.assertEqual(status.mail.mode, "outbox")
        self.assertEqual(status.metrics.pending, 1)
        self.assertEqual(status.metrics.stored_rows, 1)
        self.assertEqual(status.metrics.oldest_hour.replace(tzinfo=None), datetime(2026, 12, 1, 8))
        self.assertTrue(any("outbox" in warning for warning in status.warnings))

    def test_unreachable_mail_server_is_a_warning(self) -> None:
        settings = SimpleNamespace(SMTP_HOST="127.0.0.1", SMTP_PORT=9)
        with (
            patch("modules.system.status_service.CPU_SAMPLE_SECONDS", 0),
            patch("modules.system.status_service.socket.create_connection", side_effect=OSError),
        ):
            status = SystemStatusService(self.db, MetricsCollector(), settings).status()
        self.assertEqual(status.mail.mode, "smtp")
        self.assertFalse(status.mail.reachable)
        self.assertTrue(any("no responde" in warning for warning in status.warnings))


class AccessTests(unittest.TestCase):
    def test_both_routes_need_view_system(self) -> None:
        from modules.system.routes import router

        for path in ("/system/usage", "/system/status"):
            with self.subTest(path=path):
                route = find_route(router.routes, "GET", path)
                self.assertEqual(required_access(route), PermissionCode.VIEW_SYSTEM)

    def test_only_the_superadmin_has_it(self) -> None:
        holders = {
            role for role, (_name, _description, _login, granted) in SYSTEM_ROLES.items()
            if PermissionCode.VIEW_SYSTEM in granted
        }
        self.assertEqual(holders, {RoleCode.SUPERADMIN})

    def test_the_api_serves_both_routes(self) -> None:
        from app import app

        paths = app.openapi()["paths"]
        self.assertIn("/system/usage", paths)
        self.assertIn("/system/status", paths)
        ranges = paths["/system/usage"]["get"]["parameters"][0]["schema"]["pattern"]
        self.assertEqual(ranges, "^(24h|7d|30d|90d)$")


class ServiceMetricCountTests(unittest.TestCase):
    def test_table_starts_empty(self) -> None:
        engine, db = security_database()
        try:
            self.assertEqual(db.scalar(select(func.count()).select_from(ServiceMetric)), 0)
        finally:
            db.close()
            engine.dispose()
