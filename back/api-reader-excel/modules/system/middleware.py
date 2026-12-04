"""Middleware que mide cada petición de la API.

Anota método, plantilla de la ruta (``/courses/{course_id}``, no el id), rol de
quien la hizo, código de respuesta, tiempo y bytes enviados. El rol lo deja
``get_current_account`` en ``request.state``; sin sesión queda "anonimo".

Es ASGI puro (no ``BaseHTTPMiddleware``) para contar los bytes reales del
cuerpo y no tocar las respuestas.
"""

from time import perf_counter

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from modules.system.catalog import UNKNOWN_ROUTE
from modules.system.collector import MetricsCollector, collector as default_collector
from modules.system.entities import ANONYMOUS_ROLE

ROLE_STATE_KEY = "account_role"


def route_template(scope: Scope) -> str:
    """Plantilla de la ruta que atendió la petición."""
    route = scope.get("route")
    path = getattr(route, "path", None)
    if isinstance(path, str):
        return path
    params = scope.get("path_params") or {}
    if not params:
        return UNKNOWN_ROUTE
    # Respaldo: reemplaza cada valor de la ruta por el nombre de su parámetro.
    names = {str(value): name for name, value in params.items()}
    parts = [
        "{" + names[part] + "}" if part in names else part
        for part in str(scope.get("path", "")).split("/")
    ]
    return "/".join(parts)


class MetricsMiddleware:
    def __init__(
        self,
        app: ASGIApp,
        collector: MetricsCollector | None = None,
        session_factory=None,
    ) -> None:
        self.app = app
        self.collector = collector or default_collector
        self.session_factory = session_factory

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        started = perf_counter()
        status = 500
        sent = 0

        async def send_and_count(message: Message) -> None:
            nonlocal status, sent
            if message["type"] == "http.response.start":
                status = int(message["status"])
            elif message["type"] == "http.response.body":
                sent += len(message.get("body", b""))
            await send(message)

        try:
            await self.app(scope, receive, send_and_count)
        finally:
            matched = "route" in scope or "endpoint" in scope
            self.collector.record(
                scope.get("method", "GET"),
                route_template(scope) if matched else UNKNOWN_ROUTE,
                (scope.get("state") or {}).get(ROLE_STATE_KEY) or ANONYMOUS_ROLE,
                status,
                (perf_counter() - started) * 1000,
                sent,
            )
            if self.collector.flush_due():
                self.collector.flush_in_background(self._session_factory())

    def _session_factory(self):
        if self.session_factory is not None:
            return self.session_factory
        from core.database import SessionLocal

        return SessionLocal
