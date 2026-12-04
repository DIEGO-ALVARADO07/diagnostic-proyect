"""Consultas de Sistema → Auditoría: la lista con filtros y el resumen."""

import re
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from core.orm import utcnow
from modules.audit.catalog import (
    ACTIONS,
    FAILED_LOGIN_BURST,
    FAILED_LOGIN_WINDOW_MINUTES,
    MODULES,
    PAGE_SIZE,
    RETENTION_DAYS,
)
from modules.audit.dtos import (
    AuditActorOption,
    AuditChange,
    AuditEventResponse,
    AuditFact,
    AuditListResponse,
    AuditModuleOption,
    AuditOption,
    AuditSummaryResponse,
    FailedLoginBurst,
    MostActiveActor,
)
from modules.audit.entities import AuditEvent
from modules.security.entities import Account
from modules.security.entities.role import Role

NO_ACCOUNT = "none"
"""Filtro de persona para las acciones sin cuenta (usuario o correo que no existe)."""

_BROWSERS = (
    ("Edg/", "Edge"),
    ("OPR/", "Opera"),
    ("Firefox/", "Firefox"),
    ("Chrome/", "Chrome"),
    ("Safari/", "Safari"),
    ("curl/", "curl"),
    ("python", "Python"),
)
_SYSTEMS = (
    ("Windows", "Windows"),
    ("Android", "Android"),
    ("iPhone", "iPhone"),
    ("iPad", "iPad"),
    ("Mac OS X", "Mac"),
    ("Linux", "Linux"),
)


def _utc(moment: datetime | None) -> datetime | None:
    return moment.replace(tzinfo=timezone.utc) if moment is not None else None


def _naive_utc(moment: datetime | None) -> datetime | None:
    if moment is None or moment.tzinfo is None:
        return moment
    return moment.astimezone(timezone.utc).replace(tzinfo=None)


def browser_summary(user_agent: str | None) -> str | None:
    """"Chrome en Windows" a partir del User-Agent; ``None`` si no hay."""
    if not user_agent:
        return None
    browser = next((name for mark, name in _BROWSERS if mark in user_agent), None)
    system = next((name for mark, name in _SYSTEMS if mark in user_agent), None)
    if browser and system:
        return f"{browser} en {system}"
    return browser or system or re.split(r"[\s/;(]", user_agent, maxsplit=1)[0][:40] or None


class AuditService:
    def __init__(self, db: Session) -> None:
        self.db = db

    # --- Lista ----------------------------------------------------------------

    def list_events(
        self,
        *,
        since: datetime | None = None,
        until: datetime | None = None,
        actor: str | None = None,
        module: str | None = None,
        action: str | None = None,
        failed_only: bool = False,
        text: str | None = None,
        offset: int = 0,
        limit: int = PAGE_SIZE,
    ) -> AuditListResponse:
        conditions = []
        since, until = _naive_utc(since), _naive_utc(until)
        if since is not None:
            conditions.append(AuditEvent.occurred_at >= since)
        if until is not None:
            conditions.append(AuditEvent.occurred_at < until)
        if actor == NO_ACCOUNT:
            conditions.append(AuditEvent.actor_user_id.is_(None))
        elif actor:
            conditions.append(AuditEvent.actor_user_id == int(actor))
        if module:
            conditions.append(AuditEvent.module == module)
        if action:
            conditions.append(AuditEvent.action == action)
        if failed_only:
            conditions.append(AuditEvent.success.is_(False))
        if text and text.strip():
            pattern = f"%{text.strip()}%"
            conditions.append(or_(
                AuditEvent.actor_name.ilike(pattern),
                AuditEvent.target_label.ilike(pattern),
                AuditEvent.ip.ilike(pattern),
            ))

        total = self.db.scalar(
            select(func.count()).select_from(AuditEvent).where(*conditions)
        ) or 0
        rows = self.db.scalars(
            select(AuditEvent)
            .where(*conditions)
            .order_by(AuditEvent.occurred_at.desc(), AuditEvent.id.desc())
            .offset(offset)
            .limit(limit)
        ).all()
        roles = self._role_names()
        return AuditListResponse(
            items=[self._event(row, roles) for row in rows],
            total=total,
            offset=offset,
            limit=limit,
        )

    # --- Resumen --------------------------------------------------------------

    def summary(self, now: datetime | None = None) -> AuditSummaryResponse:
        now = now or utcnow()
        day_ago = now - timedelta(days=1)
        week_ago = now - timedelta(days=7)

        events_24h = self._count(AuditEvent.occurred_at >= day_ago)
        failed_24h = self._count(
            AuditEvent.occurred_at >= day_ago, AuditEvent.success.is_(False)
        )
        failed_logins = self.db.execute(
            select(AuditEvent.occurred_at, AuditEvent.actor_name, AuditEvent.ip)
            .where(
                AuditEvent.occurred_at >= day_ago,
                AuditEvent.action == "session.login_failed",
            )
            .order_by(AuditEvent.occurred_at)
        ).all()

        names = self._account_names()
        busiest = self.db.execute(
            select(AuditEvent.actor_user_id, func.count())
            .where(AuditEvent.occurred_at >= week_ago, AuditEvent.actor_user_id.is_not(None))
            .group_by(AuditEvent.actor_user_id)
            .order_by(func.count().desc(), AuditEvent.actor_user_id)
            .limit(1)
        ).first()
        most_active = None
        if busiest is not None:
            most_active = MostActiveActor(
                name=names.get(busiest[0]) or self._last_name(busiest[0]) or f"Cuenta {busiest[0]}",
                events=busiest[1],
            )

        return AuditSummaryResponse(
            events_24h=events_24h,
            failed_24h=failed_24h,
            failed_logins_24h=len(failed_logins),
            most_active_7d=most_active,
            bursts=_bursts(failed_logins),
            burst_attempts=FAILED_LOGIN_BURST,
            burst_window_minutes=FAILED_LOGIN_WINDOW_MINUTES,
            modules=[
                AuditModuleOption(
                    key=key,
                    label=label,
                    actions=[
                        AuditOption(key=item.code, label=item.label)
                        for item in ACTIONS.values()
                        if item.module == key
                    ],
                )
                for key, label in MODULES.items()
            ],
            actors=self._actors(names),
            retention_days=RETENTION_DAYS,
            oldest_at=_utc(self.db.scalar(select(func.min(AuditEvent.occurred_at)))),
            generated_at=_utc(now),
        )

    # --- Apoyo ----------------------------------------------------------------

    def _count(self, *conditions) -> int:
        return self.db.scalar(
            select(func.count()).select_from(AuditEvent).where(*conditions)
        ) or 0

    def _role_names(self) -> dict[str, str]:
        return dict(self.db.execute(select(Role.code, Role.name)).all())

    def _account_names(self) -> dict[int, str]:
        return {
            account_id: full_name or username
            for account_id, full_name, username in self.db.execute(
                select(Account.id, Account.full_name, Account.username)
            )
        }

    def _last_name(self, account_id: int) -> str | None:
        return self.db.scalar(
            select(AuditEvent.actor_name)
            .where(AuditEvent.actor_user_id == account_id, AuditEvent.success.is_(True))
            .order_by(AuditEvent.occurred_at.desc())
            .limit(1)
        )

    def _actors(self, names: dict[int, str]) -> list[AuditActorOption]:
        counts = self.db.execute(
            select(AuditEvent.actor_user_id, func.count()).group_by(AuditEvent.actor_user_id)
        ).all()
        options = [
            AuditActorOption(
                id=account_id,
                name=names.get(account_id) or self._last_name(account_id) or f"Cuenta {account_id}",
                events=events,
            )
            for account_id, events in counts
            if account_id is not None
        ]
        options.sort(key=lambda option: option.name.casefold())
        without = next((events for account_id, events in counts if account_id is None), 0)
        if without:
            options.append(AuditActorOption(id=None, name="Sin cuenta", events=without))
        return options

    @staticmethod
    def _event(row: AuditEvent, roles: dict[str, str]) -> AuditEventResponse:
        entry = ACTIONS.get(row.action)
        detail = row.detail or {}
        return AuditEventResponse(
            id=row.id,
            occurred_at=_utc(row.occurred_at),
            actor_id=row.actor_user_id,
            actor_name=row.actor_name,
            actor_role=row.actor_role,
            actor_role_label=roles.get(row.actor_role, row.actor_role) if row.actor_role else None,
            action=row.action,
            action_label=entry.label if entry else row.action,
            module=row.module,
            module_label=MODULES.get(row.module, row.module),
            target_type=row.target_type,
            target_id=row.target_id,
            target_label=row.target_label,
            success=row.success,
            changes=[AuditChange(**item) for item in detail.get("changes", [])],
            info=[AuditFact(**item) for item in detail.get("info", [])],
            ip=row.ip,
            browser=browser_summary(row.user_agent),
            user_agent=row.user_agent,
        )


def _bursts(rows) -> list[FailedLoginBurst]:
    """Usuarios e IP con ``FAILED_LOGIN_BURST`` intentos o más dentro de la ventana."""
    window = timedelta(minutes=FAILED_LOGIN_WINDOW_MINUTES)
    grouped: dict[tuple[str, str], list[datetime]] = {}
    for occurred_at, username, ip in rows:
        if username:
            grouped.setdefault(("username", username), []).append(occurred_at)
        if ip:
            grouped.setdefault(("ip", ip), []).append(occurred_at)

    bursts = []
    for (kind, value), times in grouped.items():
        best = (0, 0, 0)
        start = 0
        for end, moment in enumerate(times):
            while moment - times[start] > window:
                start += 1
            if end - start + 1 > best[0]:
                best = (end - start + 1, start, end)
        attempts, first, last = best
        if attempts >= FAILED_LOGIN_BURST:
            bursts.append(FailedLoginBurst(
                kind=kind,
                value=value,
                attempts=attempts,
                first_at=_utc(times[first]),
                last_at=_utc(times[last]),
            ))
    bursts.sort(key=lambda burst: (-burst.attempts, burst.kind, burst.value))
    return bursts
