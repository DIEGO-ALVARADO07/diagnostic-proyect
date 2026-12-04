"""Roles y permisos con los que arranca el sistema.

La migración ``0014_roles_and_faculties`` crea estos mismos datos (con su
propia copia, porque una migración no debe cambiar si este archivo cambia);
``0015_scoped_programs`` y ``0016_scoped_students`` les dan Programas y
Estudiantes al decano y al director de programa; ``0018_service_metrics``
agrega ``view_system`` y ``0019_audit_log``, ``view_audit`` (los dos solo
superadmin). Las pruebas usan
``seed_security_catalog`` para tener la misma base.

Decano y director de programa ven Trazabilidad y Estudiantes, limitados en la
API a los programas de su facultad o los suyos.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from modules.security.entities.permission import Permission, PermissionCode as P
from modules.security.entities.role import Role, RoleCode as R

SYSTEM_PERMISSIONS: dict[P, tuple[str, str]] = {
    P.VIEW_RESULTS: ("Ver resultados", "Dashboard, ESE y CORHUILA."),
    P.VIEW_PROGRAMS: ("Ver programas", "Módulo Programas."),
    P.VIEW_PARTICIPATION: (
        "Ver participación",
        "Participación por programa en ESE y CORHUILA: debían presentar, presentaron y faltan.",
    ),
    P.VIEW_STUDENTS: ("Ver estudiantes", "Módulo Estudiantes."),
    P.VIEW_COURSES: ("Ver cursos", "Cursos por nivel y sus estudiantes."),
    P.MANAGE_COURSES: ("Gestionar cursos", "Crear, inscribir estudiantes y eliminar cursos."),
    P.UPLOAD_EXCEL: ("Importar Excel", "Subir los archivos de ESE y CORHUILA."),
    P.MANAGE_CORHUILA_PROGRAMS: (
        "Asignar programas en CORHUILA",
        "Asignar a mano el programa de un estudiante y recalcular el cruce.",
    ),
    P.VIEW_HISTORY: ("Ver histórico", "Excel cargados y cuál está activo."),
    P.MANAGE_IMPORTS: ("Gestionar importaciones", "Ver todas las importaciones y desactivarlas."),
    P.MANAGE_ENROLLMENT: ("Gestionar matriculados", "Subir y consultar el archivo de matriculados."),
    P.READ_USERS: ("Ver usuarios", "Listado de cuentas."),
    P.UPDATE_USERS: ("Editar usuarios", "Cambiar nombre y correo de otras cuentas."),
    P.CREATE_USERS: ("Crear usuarios", "Crear cuentas."),
    P.DELETE_USERS: ("Eliminar usuarios", "Desactivar cuentas."),
    P.MANAGE_ROLES: ("Gestionar roles y permisos", "Crear, editar y desactivar roles y permisos."),
    P.MANAGE_FACULTIES: ("Gestionar facultades", "Crear facultades y asignarles programas."),
    P.VIEW_SYSTEM: (
        "Ver el sistema",
        "Consumo de los servicios y estado del servidor (módulos técnicos).",
    ),
    P.VIEW_AUDIT: (
        "Ver la auditoría",
        "Quién hizo qué: inicios de sesión y cambios de datos (módulo técnico).",
    ),
    P.READ_OWN_PROFILE: ("Ver mi perfil", "Consultar los datos propios."),
    P.UPDATE_OWN_PROFILE: ("Editar mi perfil", "Cambiar nombre, correo y contraseña propios."),
}

_PROFILE = (P.READ_OWN_PROFILE, P.UPDATE_OWN_PROFILE)

# (nombre, descripción, puede iniciar sesión, permisos). El superadmin tiene
# todos los permisos siempre, sin importar esta tabla.
SYSTEM_ROLES: dict[R, tuple[str, str, bool, tuple[P, ...]]] = {
    R.SUPERADMIN: ("Super administrador", "Administra todo el sistema.", True, tuple(P)),
    R.DIRECTIVO: (
        "Directivo",
        "Rector, vicerrector y otros directivos. Solo lectura.",
        True,
        (
            P.VIEW_RESULTS, P.VIEW_PARTICIPATION, P.VIEW_PROGRAMS, P.VIEW_STUDENTS,
            P.VIEW_COURSES, P.VIEW_HISTORY, *_PROFILE,
        ),
    ),
    R.DIRECTOR_CURRICULO: (
        "Director de currículo",
        "Antes instructor: importa Excel y gestiona cursos.",
        True,
        (
            P.VIEW_RESULTS, P.VIEW_PARTICIPATION, P.VIEW_PROGRAMS, P.VIEW_STUDENTS,
            P.VIEW_COURSES, P.MANAGE_COURSES, P.UPLOAD_EXCEL, P.MANAGE_CORHUILA_PROGRAMS,
            P.VIEW_HISTORY, P.READ_USERS, P.UPDATE_USERS, *_PROFILE,
        ),
    ),
    R.DECANO: (
        "Decano", "Solo lectura de los programas de sus facultades.", True,
        (P.VIEW_PARTICIPATION, P.VIEW_PROGRAMS, P.VIEW_STUDENTS, *_PROFILE),
    ),
    R.DIRECTOR_PROGRAMA: (
        "Director de programa", "Solo lectura de sus programas.", True,
        (P.VIEW_PARTICIPATION, P.VIEW_PROGRAMS, P.VIEW_STUDENTS, *_PROFILE),
    ),
    R.ESTUDIANTE: ("Estudiante", "Invitado: no inicia sesión.", False, ()),
}


def seed_security_catalog(db: Session) -> None:
    """Crea los roles y permisos del sistema que falten (no toca los que existan)."""
    permissions = {p.code: p for p in db.scalars(select(Permission))}
    for code, (name, description) in SYSTEM_PERMISSIONS.items():
        if code not in permissions:
            permissions[code] = Permission(
                code=code.value, name=name, description=description, is_system=True
            )
            db.add(permissions[code])
    existing_roles = set(db.scalars(select(Role.code)))
    for code, (name, description, can_login, granted) in SYSTEM_ROLES.items():
        if code in existing_roles:
            continue
        db.add(
            Role(
                code=code.value,
                name=name,
                description=description,
                can_login=can_login,
                is_system=True,
                permissions=[permissions[p] for p in granted],
            )
        )
    db.flush()
