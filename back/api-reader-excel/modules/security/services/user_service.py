"""Cuentas de usuario.

Reglas:
- Solo el superadmin crea cuentas, las desactiva, las reactiva y las elimina
  permanentemente. Eliminar permanentemente solo se puede sobre una cuenta ya
  desactivada, y queda en el registro de eliminaciones.
- Nadie se desactiva ni se elimina a sí mismo, y siempre queda al menos un
  superadmin activo. El rol superadmin no se asigna desde la API (lo crea el
  arranque inicial).
- **Alcance:** un decano lleva al menos una facultad; un director de programa,
  al menos un programa. Los demás roles no llevan ninguna de las dos.
- Cualquiera edita su propio nombre, correo y contraseña, pero no su usuario,
  su rol ni su alcance.
- Quien tiene ``update_users`` (sin ser superadmin) edita nombre y correo de
  otros, pero no superadmins, ni usuarios, roles, contraseñas o alcance.
- Cada cambio queda en la auditoría con los campos que cambiaron.
"""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from core.exceptions import ConflictError, ForbiddenError, InvalidDataError, NotFoundError
from core.orm import utcnow
from modules.audit.recorder import Detail, changes, detail, info, record_event
from modules.audit.repository import record_permanent_deletion
from modules.faculties.repository import FacultyRepository, ProgramRepository
from modules.security.access import has_permission, is_superadmin, permission_codes
from modules.security.dtos.requests.users import (
    ProfileUpdateRequest,
    UserCreateRequest,
    UserUpdateRequest,
)
from modules.security.dtos.responses.users import MyProfileResponse, UserResponse
from modules.security.entities import Account
from modules.security.entities.permission import PermissionCode
from modules.security.entities.role import SCOPED_BY_FACULTY, SCOPED_BY_PROGRAM, RoleCode
from modules.security.repositories.account_repository import AccountRepository
from modules.security.repositories.role_repository import RoleRepository
from modules.security.repositories.token_repository import TokenRepository
from modules.security.security import hash_password

USER_NOT_FOUND = "Usuario no encontrado."
_ADMIN_ONLY_FIELDS = {"username", "role", "password", "faculty_ids", "program_ids"}


class UserService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.accounts = AccountRepository(db)
        self.roles = RoleRepository(db)
        self.tokens = TokenRepository(db)

    # --- Consultas ---------------------------------------------------------

    def list_users(self, actor: Account, offset: int, limit: int) -> list[UserResponse]:
        accounts = self.accounts.list(
            active=True, offset=offset, limit=limit,
            include_superadmins=is_superadmin(actor),
        )
        return [UserResponse.model_validate(account) for account in accounts]

    def list_inactive_users(self, offset: int, limit: int) -> list[UserResponse]:
        accounts = self.accounts.list(active=False, offset=offset, limit=limit)
        return [UserResponse.model_validate(account) for account in accounts]

    def read_my_profile(self, actor: Account) -> MyProfileResponse:
        return MyProfileResponse(
            **UserResponse.model_validate(actor).model_dump(),
            permissions=permission_codes(self.db, actor),
        )

    def read_user(self, user_id: int, actor: Account) -> UserResponse:
        if user_id == actor.id:
            return UserResponse.model_validate(actor)
        if not has_permission(self.db, actor, PermissionCode.READ_USERS):
            raise ForbiddenError("No tienes permisos para consultar usuarios.")
        target = self._active_user(user_id)
        if is_superadmin(target) and not is_superadmin(actor):
            raise NotFoundError(USER_NOT_FOUND)
        return UserResponse.model_validate(target)

    # --- Crear y editar ----------------------------------------------------

    def create_user(self, payload: UserCreateRequest, actor: Account) -> UserResponse:
        if not is_superadmin(actor):
            raise ForbiddenError("Solo el superadmin crea cuentas.")
        account = Account(
            username=payload.username,
            email=payload.email,
            full_name=payload.full_name,
            password_hash=hash_password(payload.password.get_secret_value()),
        )
        self._assign_role(account, payload.role, payload.faculty_ids, payload.program_ids)
        self.accounts.add(account)
        return self._commit(
            account, "user.create", actor,
            detail(facts=info({
                field: value for field, value in self._snapshot(account).items()
                if field != "Activa"
            })),
        )

    def update_my_profile(
        self, payload: ProfileUpdateRequest, actor: Account
    ) -> MyProfileResponse:
        changes = self._changes(payload)
        if not changes:
            raise InvalidDataError("No se enviaron cambios.")
        before = self._snapshot(actor)
        self._apply_profile_changes(actor, changes)
        self._commit(actor, "user.profile", actor, self._diff(before, actor))
        return self.read_my_profile(actor)

    def update_user(
        self, user_id: int, payload: UserUpdateRequest, actor: Account
    ) -> UserResponse:
        changes = self._changes(payload)
        if not changes:
            raise InvalidDataError("No se enviaron cambios.")

        if user_id == actor.id:
            if changes.keys() & {"username", "role", "faculty_ids", "program_ids"}:
                raise ForbiddenError("No puedes cambiar tu usuario, tu rol ni tu alcance.")
            before = self._snapshot(actor)
            self._apply_profile_changes(actor, changes)
            return self._commit(actor, "user.profile", actor, self._diff(before, actor))

        target = self._active_user(user_id)
        if not is_superadmin(actor):
            if not has_permission(self.db, actor, PermissionCode.UPDATE_USERS):
                raise ForbiddenError("Solo puedes editar tus propios datos.")
            if is_superadmin(target):
                raise ForbiddenError("No puedes modificar superadmins.")
            if changes.keys() & _ADMIN_ONLY_FIELDS:
                raise ForbiddenError(
                    "Solo el superadmin cambia usuarios, roles, contraseñas y alcance."
                )
        elif is_superadmin(target) and changes.keys() & {"role", "faculty_ids", "program_ids"}:
            raise ForbiddenError("No se puede cambiar el rol de un superadmin.")

        before = self._snapshot(target)
        if changes.keys() & {"role", "faculty_ids", "program_ids"}:
            role = changes.pop("role", target.role)
            # Al cambiar de rol, el alcance que no se envía queda vacío (el de
            # un decano no le sirve a un directivo).
            keep_scope = role == target.role
            self._assign_role(
                target,
                role,
                changes.pop("faculty_ids", target.faculty_ids if keep_scope else []),
                changes.pop("program_ids", target.program_ids if keep_scope else []),
            )
        self._apply_profile_changes(target, changes)
        return self._commit(target, "user.update", actor, self._diff(before, target))

    # --- Desactivar, reactivar y eliminar ----------------------------------

    def deactivate_user(self, user_id: int, actor: Account) -> None:
        target = self._active_user(user_id)
        if target.id == actor.id:
            raise ConflictError("No puedes desactivar tu propia cuenta.")
        if is_superadmin(target) and self.accounts.count_active_by_role(RoleCode.SUPERADMIN) <= 1:
            raise ConflictError("No se puede desactivar el último superadmin activo.")
        target.deactivate(actor.id)
        self.tokens.revoke_for_user(target.id)
        record_event(self.db, "user.deactivate", actor, **_about(target))
        self.db.commit()

    def reactivate_user(self, user_id: int, actor: Account) -> UserResponse:
        target = self._inactive_user(user_id)
        target.reactivate()
        return self._commit(target, "user.reactivate", actor)

    def delete_user_permanently(self, user_id: int, actor: Account) -> None:
        target = self._inactive_user(user_id)
        if target.id == actor.id:
            raise ConflictError("No puedes eliminar tu propia cuenta.")
        record_permanent_deletion(
            self.db, "account", target.id, f"{target.username} ({target.full_name})", actor
        )
        self.accounts.delete(target)
        self.db.commit()

    # --- Ayudas ------------------------------------------------------------

    def _assign_role(
        self,
        account: Account,
        role_code: str,
        faculty_ids: list[int],
        program_ids: list[int],
    ) -> None:
        """Pone el rol y su alcance, con las reglas de cada rol."""
        if role_code == RoleCode.SUPERADMIN:
            raise ForbiddenError("El rol superadmin no se asigna desde aquí.")
        role = self.roles.get_by_code(role_code)
        if role is None or not role.is_active:
            raise InvalidDataError("El rol no existe o está desactivado.")

        if role_code == SCOPED_BY_FACULTY:
            if not faculty_ids or program_ids:
                raise InvalidDataError("Un decano lleva al menos una facultad y ningún programa.")
            found = FacultyRepository(self.db).get_many(faculty_ids)
            if len(found) != len(set(faculty_ids)) or not all(f.is_active for f in found):
                raise InvalidDataError("Alguna facultad no existe o está desactivada.")
        elif role_code == SCOPED_BY_PROGRAM:
            if not program_ids or faculty_ids:
                raise InvalidDataError(
                    "Un director de programa lleva al menos un programa y ninguna facultad."
                )
            found = ProgramRepository(self.db).get_many(program_ids)
            if len(found) != len(set(program_ids)) or not all(p.is_active for p in found):
                raise InvalidDataError("Algún programa no existe o está inactivo.")
        elif faculty_ids or program_ids:
            raise InvalidDataError("Este rol no lleva facultades ni programas.")

        account.role = role.code
        account.role_record = role
        account.set_scope(faculty_ids, program_ids)

    def _active_user(self, user_id: int) -> Account:
        account = self.accounts.get(user_id)
        if account is None or not account.is_active:
            raise NotFoundError(USER_NOT_FOUND)
        return account

    def _inactive_user(self, user_id: int) -> Account:
        account = self.accounts.get(user_id)
        if account is None:
            raise NotFoundError(USER_NOT_FOUND)
        if account.is_active:
            raise ConflictError("Primero hay que desactivar la cuenta.")
        return account

    @staticmethod
    def _changes(payload: ProfileUpdateRequest | UserUpdateRequest) -> dict[str, object]:
        return {
            key: value
            for key, value in payload.model_dump(exclude_unset=True).items()
            if value is not None
        }

    @staticmethod
    def _apply_profile_changes(account: Account, changes: dict[str, object]) -> None:
        for field, value in changes.items():
            setattr(account, field, value)

    def _snapshot(self, account: Account) -> dict[str, object]:
        """Los datos de la cuenta como se ven en pantalla, para la auditoría."""
        faculties = FacultyRepository(self.db).get_many(account.faculty_ids)
        programs = ProgramRepository(self.db).names(account.program_ids)
        return {
            "Usuario": account.username,
            "Nombre": account.full_name,
            "Correo": account.email,
            "Rol": account.role_record.name if account.role_record else account.role,
            "Facultades": [faculty.name for faculty in faculties],
            "Programas": list(programs.values()),
            "Activa": account.is_active,
        }

    def _diff(self, before: dict[str, object], account: Account) -> Detail | None:
        after = self._snapshot(account)
        return detail(changes({field: (before[field], after[field]) for field in before}))

    def _commit(
        self,
        account: Account,
        audit_action: str,
        actor: Account,
        audit_detail: Detail | None = None,
    ) -> UserResponse:
        """Guarda la cuenta y su acción en la auditoría, en la misma transacción."""
        account.updated_at = utcnow()
        try:
            self.db.flush()
            record_event(self.db, audit_action, actor, **_about(account), detail=audit_detail)
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            raise ConflictError("El nombre de usuario o correo ya está en uso.") from None
        self.db.refresh(account)
        return UserResponse.model_validate(account)


def _about(account: Account) -> dict[str, object]:
    return {
        "target_type": "account",
        "target_id": account.id,
        "target_label": f"{account.username} ({account.full_name})",
    }
