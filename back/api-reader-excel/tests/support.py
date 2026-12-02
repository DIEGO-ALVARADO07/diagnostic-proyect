"""Ayudas compartidas por las pruebas de seguridad y permisos."""

from fastapi.routing import APIRoute
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from core.orm import Base
from modules.security.catalog import seed_security_catalog
from modules.security.dependencies import require_superadmin
from modules.security.entities import Account
from modules.security.entities.permission import PermissionCode

SUPERADMIN_ONLY = "superadmin"


def find_route(routes, method: str, path: str) -> APIRoute:
    return next(
        route
        for route in routes
        if isinstance(route, APIRoute) and route.path == path and method in route.methods
    )


def required_access(
    route: APIRoute,
) -> PermissionCode | tuple[PermissionCode, ...] | str | None:
    """Qué pide la ruta: un permiso, varios (basta uno), ``"superadmin"`` o nada."""
    for dependency in route.dependant.dependencies:
        if dependency.call is require_superadmin:
            return SUPERADMIN_ONLY
        for attribute in ("required_permission", "required_permissions"):
            permission = getattr(dependency.call, attribute, None)
            if permission is not None:
                return permission
    return None


def security_database() -> tuple[Engine, Session]:
    """Base SQLite en memoria con los roles y permisos del sistema."""
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    seed_security_catalog(session)
    session.commit()
    return engine, session


def make_account(session: Session, username: str, role: str, **extra) -> Account:
    account = Account(
        username=username,
        email=f"{username}@example.com",
        full_name=username.title(),
        password_hash=extra.pop("password_hash", "unused"),
        role=role,
        is_active=extra.pop("is_active", True),
        **extra,
    )
    session.add(account)
    session.commit()
    return account
