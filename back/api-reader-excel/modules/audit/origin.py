"""Desde dónde llega cada petición: IP y navegador.

El navegador no habla con la API: habla con el front en PHP, y PHP llama a la
API. Por eso la API ve siempre la IP de PHP (``127.0.0.1`` en el mismo
equipo). PHP reenvía la IP y el navegador reales en ``X-Client-IP`` y
``X-Client-Agent``; la API solo les cree si la petición llega desde una
dirección de confianza (``TRUSTED_PROXIES`` en ``core/.env``). Si no, usa la
dirección que ve.

Un middleware ASGI guarda el origen en una ``ContextVar`` para que los
servicios lo lean sin recibir la petición.
"""

from contextvars import ContextVar
from dataclasses import dataclass
from ipaddress import ip_address

from starlette.types import ASGIApp, Receive, Scope, Send

CLIENT_IP_HEADER = b"x-client-ip"
CLIENT_AGENT_HEADER = b"x-client-agent"
MAX_AGENT_LENGTH = 255


@dataclass(frozen=True)
class RequestOrigin:
    ip: str | None = None
    user_agent: str | None = None


_origin: ContextVar[RequestOrigin] = ContextVar("audit_request_origin", default=RequestOrigin())


def current_origin() -> RequestOrigin:
    return _origin.get()


def set_origin(origin: RequestOrigin):
    """Para pruebas y tareas fuera de una petición; devuelve el token para ``reset_origin``."""
    return _origin.set(origin)


def reset_origin(token) -> None:
    _origin.reset(token)


def parse_trusted(value: str | None) -> frozenset[str]:
    return frozenset(part.strip() for part in (value or "").split(",") if part.strip())


def _valid_ip(value: str | None) -> str | None:
    if not value:
        return None
    candidate = value.split(",")[0].strip()
    try:
        return str(ip_address(candidate))
    except ValueError:
        return None


def origin_from_scope(scope: Scope, trusted: frozenset[str]) -> RequestOrigin:
    headers = {key.lower(): value for key, value in scope.get("headers") or []}
    client = scope.get("client")
    peer = client[0] if client else None
    ip = _valid_ip(peer) or peer
    agent = headers.get(b"user-agent")
    if peer in trusted:
        ip = _valid_ip(headers.get(CLIENT_IP_HEADER, b"").decode("latin-1")) or ip
        agent = headers.get(CLIENT_AGENT_HEADER) or agent
    text = agent.decode("latin-1", "replace")[:MAX_AGENT_LENGTH] if agent else None
    return RequestOrigin(ip=ip, user_agent=text or None)


class RequestOriginMiddleware:
    def __init__(self, app: ASGIApp, trusted_proxies: str | None = None) -> None:
        self.app = app
        if trusted_proxies is None:
            from core.config import settings

            trusted_proxies = settings.TRUSTED_PROXIES
        self.trusted = parse_trusted(trusted_proxies)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        token = _origin.set(origin_from_scope(scope, self.trusted))
        try:
            await self.app(scope, receive, send)
        finally:
            _origin.reset(token)
