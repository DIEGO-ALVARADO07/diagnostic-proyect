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

Solo se guarda el hash del código (SHA-256 con el id de la cuenta).
"""

import secrets
from datetime import timedelta
from hashlib import sha256

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.exceptions import ForbiddenError, InvalidDataError, NotFoundError
from core.mailer import mask_email, send_email
from core.orm import utcnow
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


class PasswordCodeService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.accounts = AccountRepository(db)
        self.tokens = TokenRepository(db)

    def request_code(self, email: str) -> str:
        account = self._account(email)
        if account is None:
            raise NotFoundError(UNKNOWN_EMAIL)
        template = SENT_CODE if self._send(account) else RECENT_CODE
        return template.format(email=mask_email(account.email))

    # --- El superadmin, para otra cuenta --------------------------------------

    def request_code_for(self, user_id: int, actor: Account) -> str:
        account = self._target(user_id, actor)
        if not self._send(account):
            return f"Ya se envió un código a {mask_email(account.email)} hace menos de un minuto. Pídele a la persona que te lo dicte."
        return f"Enviamos un código a {mask_email(account.email)}. Pídele a la persona que te lo dicte."

    def verify_code_for(self, user_id: int, code: str, actor: Account) -> None:
        self.verify_code(self._target(user_id, actor).email, code)

    def reset_password_for(self, user_id: int, code: str, password: str, actor: Account) -> None:
        self.reset_password(self._target(user_id, actor).email, code, password)

    def _target(self, user_id: int, actor: Account) -> Account:
        if user_id == actor.id:
            raise ForbiddenError("Tu contraseña se cambia desde Mi perfil.")
        account = self.accounts.get_active_by_id(user_id)
        if account is None or not can_log_in(account):
            raise NotFoundError("La cuenta no existe, está desactivada o no inicia sesión.")
        return account

    # --- Envío ------------------------------------------------------------------

    def _send(self, account: Account) -> bool:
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
        self.db.commit()
        return True

    def verify_code(self, email: str, code: str) -> None:
        self._check(email, code)
        self.db.commit()

    def reset_password(self, email: str, code: str, password: str) -> None:
        account, entry = self._check(email, code)
        account.password_hash = hash_password(password)
        account.updated_at = utcnow()
        entry.used_at = utcnow()
        self.tokens.revoke_for_user(account.id)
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

    def _check(self, email: str, code: str) -> tuple[Account, PasswordCode]:
        """La cuenta y su código vigente; si el código no coincide, suma un intento."""
        account = self._account(email)
        entry = self._latest(account.id) if account is not None else None
        now = utcnow()
        if (
            entry is None
            or entry.used_at is not None
            or entry.expires_at <= now
            or entry.attempts >= MAX_ATTEMPTS
        ):
            raise InvalidDataError(INVALID_CODE)
        if not secrets.compare_digest(entry.code_hash, _hash(account.id, code.strip())):
            entry.attempts += 1
            self.db.commit()
            raise InvalidDataError(INVALID_CODE)
        return account, entry
