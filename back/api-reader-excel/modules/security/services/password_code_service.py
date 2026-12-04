"""Cambiar la contraseña con un código enviado al correo registrado.

Flujo (Mi perfil, "¿Olvidaste tu contraseña?" del login y, para otra cuenta,
el superadmin en Seguridad → Usuarios → Editar: la persona le dicta el código
que le llegó):

1. ``request_code(email)``: si hay una cuenta activa con ese correo, se le
   envía un código de 6 dígitos que vence en ``CODE_TTL_MINUTES``. Si no la
   hay, se avisa (``404``) y no se envía nada: el usuario prefirió decirlo
   claramente, aunque así se puede saber qué correos están registrados (es una
   aplicación interna). Un código nuevo anula los anteriores, y no se envía
   otro antes de ``RESEND_SECONDS``.
2. ``verify_code(email, code)``: confirma el código sin gastarlo (la pantalla
   pasa entonces a pedir la contraseña nueva). Cada intento fallido cuenta; con
   ``MAX_ATTEMPTS`` el código deja de servir.
3. ``reset_password(email, code, password)``: vuelve a revisar el código,
   cambia la contraseña, gasta el código y cierra todas las sesiones de la
   cuenta.

Solo se guarda el hash del código (SHA-256 con el id de la cuenta). La
auditoría anota cada código enviado, cada código errado o vencido, el correo
no registrado y cada cambio de contraseña; nunca el código ni la contraseña.
"""

import secrets
from datetime import timedelta
from hashlib import sha256

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.exceptions import ForbiddenError, InvalidDataError, NotFoundError
from core.mailer import mask_email, send_email
from core.orm import utcnow
from modules.audit.recorder import detail, info, record_event
from modules.security.dependencies import can_log_in
from modules.security.entities import Account, PasswordCode
from modules.security.repositories.account_repository import AccountRepository
from modules.security.repositories.token_repository import TokenRepository
from modules.security.security import hash_password

CODE_TTL_MINUTES = 15
RESEND_SECONDS = 60
MAX_ATTEMPTS = 5

INVALID_CODE = "El código no es válido o ya venció. Pide uno nuevo."
UNKNOWN_EMAIL = (
    "No hay una cuenta activa con ese correo. Revisa que esté bien escrito o "
    "pídele ayuda al administrador."
)
RECENT_CODE = "Ya enviamos un código a {email} hace menos de un minuto. Revisa tu correo (también el de no deseado)."
SENT_CODE = "Te enviamos un código a {email}. Revisa tu correo (también el de no deseado)."


def _hash(user_id: int, code: str) -> str:
    return sha256(f"{user_id}:{code}".encode("utf-8")).hexdigest()


def _normalize(email: str) -> str:
    return email.strip().casefold()


def _about(account: Account) -> dict[str, object]:
    return {
        "target_type": "account",
        "target_id": account.id,
        "target_label": f"{account.username} ({account.full_name})",
    }


class PasswordCodeService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.accounts = AccountRepository(db)
        self.tokens = TokenRepository(db)

    def request_code(self, email: str) -> str:
        account = self._account(email)
        if account is None:
            record_event(
                self.db,
                "password.code_request",
                success=False,
                detail=detail(facts=info({
                    "Correo escrito": _normalize(email)[:120],
                    "Motivo": "No hay una cuenta activa con ese correo",
                })),
            )
            self.db.commit()
            raise NotFoundError(UNKNOWN_EMAIL)
        sent = self._send(account, account, "password.code_request")
        template = SENT_CODE if sent else RECENT_CODE
        return template.format(email=mask_email(account.email))

    # --- El superadmin, para otra cuenta --------------------------------------

    def request_code_for(self, user_id: int, actor: Account) -> str:
        account = self._target(user_id, actor)
        if not self._send(account, actor, "password.code_request_for"):
            return f"Ya se envió un código a {mask_email(account.email)} hace menos de un minuto. Pídele a la persona que te lo dicte."
        return f"Enviamos un código a {mask_email(account.email)}. Pídele a la persona que te lo dicte."

    def verify_code_for(self, user_id: int, code: str, actor: Account) -> None:
        self.verify_code(self._target(user_id, actor).email, code, actor)

    def reset_password_for(self, user_id: int, code: str, password: str, actor: Account) -> None:
        self.reset_password(self._target(user_id, actor).email, code, password, actor)

    def _target(self, user_id: int, actor: Account) -> Account:
        if user_id == actor.id:
            raise ForbiddenError("Tu contraseña se cambia desde Mi perfil.")
        account = self.accounts.get_active_by_id(user_id)
        if account is None or not can_log_in(account):
            raise NotFoundError("La cuenta no existe, está desactivada o no inicia sesión.")
        return account

    # --- Envío ------------------------------------------------------------------

    def _send(self, account: Account, actor: Account, audit_action: str) -> bool:
        """Envía un código nuevo; ``False`` si ya se envió uno hace menos de un minuto."""
        now = utcnow()
        latest = self._latest(account.id)
        if latest is not None and latest.created_at > now - timedelta(seconds=RESEND_SECONDS):
            return False

        for pending in self._pending(account.id):
            pending.used_at = now
        code = f"{secrets.randbelow(10**6):06d}"
        self.db.add(PasswordCode(
            user_id=account.id,
            code_hash=_hash(account.id, code),
            expires_at=now + timedelta(minutes=CODE_TTL_MINUTES),
            attempts=0,
        ))
        # Se envía antes de guardar: si el correo falla, no queda un código huérfano.
        send_email(
            account.email,
            "Código para cambiar tu contraseña",
            f"Hola, {account.full_name}.\n\n"
            f"Tu código para cambiar la contraseña del Diagnóstico académico es:\n\n"
            f"    {code}\n\n"
            f"Vence en {CODE_TTL_MINUTES} minutos y solo sirve una vez.\n"
            "Si no lo pediste, ignora este correo: tu contraseña no cambia.\n"
            "Si el administrador te lo pide para cambiar tu contraseña, díctaselo solo a él.\n",
        )
        record_event(
            self.db, audit_action, actor, **_about(account),
            detail=detail(facts=info({"Enviado a": mask_email(account.email)})),
        )
        self.db.commit()
        return True

    def verify_code(self, email: str, code: str, actor: Account | None = None) -> None:
        self._check(email, code, actor)
        self.db.commit()

    def reset_password(
        self, email: str, code: str, password: str, actor: Account | None = None
    ) -> None:
        account, entry = self._check(email, code, actor)
        account.password_hash = hash_password(password)
        account.updated_at = utcnow()
        entry.used_at = utcnow()
        self.tokens.revoke_for_user(account.id)
        if actor is None:
            record_event(self.db, "password.change", account, **_about(account))
        else:
            record_event(self.db, "password.change_for", actor, **_about(account))
        self.db.commit()

    # --- Apoyo ------------------------------------------------------------

    def _account(self, email: str) -> Account | None:
        account = self.accounts.get_by_email(_normalize(email))
        return account if account is not None and can_log_in(account) else None

    def _latest(self, user_id: int) -> PasswordCode | None:
        return self.db.scalar(
            select(PasswordCode)
            .where(PasswordCode.user_id == user_id)
            .order_by(PasswordCode.created_at.desc(), PasswordCode.id.desc())
            .limit(1)
        )

    def _pending(self, user_id: int) -> list[PasswordCode]:
        return list(self.db.scalars(
            select(PasswordCode).where(
                PasswordCode.user_id == user_id, PasswordCode.used_at.is_(None)
            )
        ))

    def _check(
        self, email: str, code: str, actor: Account | None = None
    ) -> tuple[Account, PasswordCode]:
        """La cuenta y su código vigente; si el código no coincide, suma un intento.

        ``actor`` es el superadmin cuando cambia la contraseña de otra cuenta.
        """
        account = self._account(email)
        entry = self._latest(account.id) if account is not None else None
        now = utcnow()
        if account is None:
            reason = "No hay una cuenta activa con ese correo"
        elif entry is None or entry.used_at is not None:
            reason = "No hay un código pendiente"
        elif entry.expires_at <= now:
            reason = "El código venció"
        elif entry.attempts >= MAX_ATTEMPTS:
            reason = f"Se agotaron los {MAX_ATTEMPTS} intentos"
        elif not secrets.compare_digest(entry.code_hash, _hash(account.id, code.strip())):
            entry.attempts += 1
            reason = f"Código incorrecto (intento {entry.attempts} de {MAX_ATTEMPTS})"
        else:
            return account, entry
        record_event(
            self.db,
            "password.code_check",
            actor or account,
            **(_about(account) if account is not None else {}),
            success=False,
            detail=detail(facts=info({
                "Correo escrito": None if account is not None else _normalize(email)[:120],
                "Motivo": reason,
            })),
        )
        self.db.commit()
        raise InvalidDataError(INVALID_CODE)
