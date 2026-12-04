"""Servicios de la API, rangos de tiempo y umbrales de "Necesita apoyo".

Un **servicio** agrupa las rutas de una parte del sistema (Cursos, Seguridad…).
Se decide por la plantilla de la ruta, así que una ruta nueva cae sola en su
servicio si empieza igual que las demás.
"""

BUCKETS_MS: tuple[int, ...] = (100, 250, 500, 1000, 2000, 5000)
"""Límites del histograma; lo que pasa de 5000 ms va al último rango."""
BUCKET_COLUMNS: tuple[str, ...] = (
    "le_100", "le_250", "le_500", "le_1000", "le_2000", "le_5000", "gt_5000",
)

SLOW_P95_MS = 2000
"""Necesita apoyo si más del 5 % de sus peticiones tarda más que esto."""
SERVER_ERROR_RATE = 0.05
"""Necesita apoyo si más de este porcentaje termina en error 5xx."""
RETENTION_DAYS = 90
FLUSH_SECONDS = 60

UNKNOWN_ROUTE = "(sin ruta)"
"""Peticiones a direcciones que no existen: se juntan en una sola fila."""

SERVICES: dict[str, str] = {
    "auth": "Autenticación y contraseñas",
    "security": "Seguridad (usuarios, roles y facultades)",
    "results": "Dashboard, ESE y CORHUILA",
    "imports": "Importar Excel e importaciones",
    "trace": "Trazabilidad",
    "students": "Estudiantes",
    "courses": "Cursos",
    "enrollment": "Matriculados",
    "system": "Sistema",
    "other": "Otras rutas",
}

_IMPORT_ROUTES = ("/excel/dashboard/import", "/excel/read", "/excel/dashboard/admin/imports")


def service_of(route: str) -> str:
    """Servicio al que pertenece la plantilla de una ruta."""
    if route.startswith("/auth") or route.startswith("/users/{user_id}/password"):
        return "auth"
    if route.startswith(("/users", "/roles", "/permissions", "/faculties")):
        return "security"
    if route.startswith(("/excel/dashboard/trace", "/excel/dashboard/progress")):
        return "trace"
    if route.startswith("/excel/dashboard/students"):
        return "students"
    if route.startswith(_IMPORT_ROUTES):
        return "imports"
    if route.startswith("/excel"):
        return "results"
    if route.startswith("/courses"):
        return "courses"
    if route.startswith("/enrollment"):
        return "enrollment"
    if route.startswith(("/system", "/health")):
        return "system"
    return "other"


def bucket_index(elapsed_ms: float) -> int:
    for index, limit in enumerate(BUCKETS_MS):
        if elapsed_ms <= limit:
            return index
    return len(BUCKETS_MS)


def percentile_bound(buckets: list[int], share: float = 0.95) -> int | None:
    """Límite del rango donde cae el percentil (``None`` = más de 5000 ms)."""
    total = sum(buckets)
    if total == 0:
        return 0
    needed = share * total
    running = 0
    for index, count in enumerate(buckets):
        running += count
        if running >= needed:
            return BUCKETS_MS[index] if index < len(BUCKETS_MS) else None
    return None


def bound_label(bound: int | None) -> str:
    if bound is None:
        return f"> {BUCKETS_MS[-1] // 1000} s"
    if bound >= 1000:
        return f"≤ {bound // 1000} s"
    return f"≤ {bound} ms"
