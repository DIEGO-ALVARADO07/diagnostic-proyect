"""Anotar una acción en la auditoría.

Los servicios llaman a ``record_event`` **antes** de su ``commit``: la acción y
su registro se guardan juntos, y si la acción falla no queda registro. Los
intentos fallidos (inicio de sesión, código de contraseña, importación que no
se pudo leer) se anotan con ``success=False`` y su servicio los confirma antes
de responder con el error.

Nunca se anotan contraseñas, códigos ni tokens.
"""

from collections.abc import Iterable, Mapping
from datetime import datetime, timedelta

from sqlalchemy import delete
from sqlalchemy.orm import Session

from core.orm import utcnow
from modules.audit.catalog import RETENTION_DAYS, action
from modules.audit.entities import AuditEvent
from modules.audit.origin import current_origin

_last_purge: datetime | None = None

Detail = dict[str, list[dict[str, str]]]


def _text(value: object) -> str:
    if value is None or value == "":
        return "—"
    if isinstance(value, bool):
        return "Sí" if value else "No"
    if isinstance(value, (list, tuple, set, frozenset)):
        items = sorted(str(item) for item in value)
        return ", ".join(items) if items else "—"
    return str(value)


def changes(fields: Mapping[str, tuple[object, object]]) -> list[dict[str, str]]:
    """``{"Nombre": (antes, después)}`` → solo los campos que cambiaron."""
    result = []
    for field, (before, after) in fields.items():
        before_text, after_text = _text(before), _text(after)
        if before_text != after_text:
            result.append({"field": field, "before": before_text, "after": after_text})
    return result


def info(fields: Mapping[str, object]) -> list[dict[str, str]]:
    """``{"Archivo": "x.xlsx"}`` → datos de la acción, sin los vacíos."""
    return [
        {"field": field, "value": _text(value)}
        for field, value in fields.items()
        if value is not None and value != ""
    ]


def detail(
    changed: Iterable[dict[str, str]] = (), facts: Iterable[dict[str, str]] = ()
) -> Detail | None:
    result: Detail = {}
    changed, facts = list(changed), list(facts)
    if changed:
        result["changes"] = changed
    if facts:
        result["info"] = facts
    return result or None


def record_event(
    db: Session,
    code: str,
    actor=None,
    *,
    actor_name: str | None = None,
    target_type: str | None = None,
    target_id: int | str | None = None,
    target_label: str | None = None,
    success: bool = True,
    detail: Detail | None = None,
) -> AuditEvent:
    """Agrega la fila a la sesión (no confirma). ``actor`` es la ``Account``."""
    entry = action(code)
    origin = current_origin()
    name = actor_name
    if name is None and actor is not None:
        name = actor.full_name or actor.username
    event = AuditEvent(
        occurred_at=utcnow(),
        actor_user_id=getattr(actor, "id", None),
        actor_name=name[:200] if name else None,
        actor_role=getattr(actor, "role", None),
        action=entry.code,
        module=entry.module,
        target_type=target_type,
        target_id=None if target_id is None else str(target_id)[:64],
        target_label=target_label[:255] if target_label else None,
        success=success,
        detail=detail,
        ip=origin.ip,
        user_agent=origin.user_agent,
    )
    db.add(event)
    _purge_if_due(db)
    return event


def _purge_if_due(db: Session) -> None:
    """Una vez al día, con la siguiente acción, borra lo que pasa de 2 años."""
    global _last_purge
    now = utcnow()
    if _last_purge is not None and now - _last_purge < timedelta(days=1):
        return
    _last_purge = now
    db.execute(
        delete(AuditEvent).where(AuditEvent.occurred_at < now - timedelta(days=RETENTION_DAYS))
    )
