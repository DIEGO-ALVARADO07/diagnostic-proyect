"""Qué acciones quedan en la auditoría y cómo se llaman en pantalla.

Cada acción tiene un código (``user.update``), el módulo al que pertenece y
una frase en pasado ("Editó una cuenta"). Las consultas no se registran: solo
lo que cambia datos, los inicios de sesión y los códigos de contraseña.
"""

from dataclasses import dataclass

RETENTION_DAYS = 730
"""La auditoría se conserva 2 años."""
PAGE_SIZE = 50
FAILED_LOGIN_BURST = 5
"""Intentos fallidos de un mismo usuario o IP que se resaltan…"""
FAILED_LOGIN_WINDOW_MINUTES = 15
"""…si ocurren dentro de esta ventana."""


@dataclass(frozen=True)
class AuditAction:
    code: str
    module: str
    label: str


MODULES: dict[str, str] = {
    "session": "Sesión",
    "password": "Contraseñas",
    "users": "Cuentas",
    "roles": "Roles",
    "permissions": "Permisos",
    "faculties": "Facultades",
    "imports": "Importaciones",
    "enrollment": "Matriculados",
    "courses": "Cursos",
}

_ACTIONS = (
    AuditAction("session.login", "session", "Inició sesión"),
    AuditAction("session.login_failed", "session", "Intentó iniciar sesión"),
    AuditAction("session.logout", "session", "Cerró sesión"),
    AuditAction("password.code_request", "password", "Pidió un código para cambiar la contraseña"),
    AuditAction("password.code_check", "password", "Escribió un código de contraseña"),
    AuditAction("password.change", "password", "Cambió su contraseña con un código"),
    AuditAction("password.code_request_for", "password", "Envió un código a otra cuenta"),
    AuditAction("password.change_for", "password", "Cambió la contraseña de otra cuenta"),
    AuditAction("user.create", "users", "Creó una cuenta"),
    AuditAction("user.update", "users", "Editó una cuenta"),
    AuditAction("user.profile", "users", "Editó su perfil"),
    AuditAction("user.deactivate", "users", "Desactivó una cuenta"),
    AuditAction("user.reactivate", "users", "Reactivó una cuenta"),
    AuditAction("user.delete", "users", "Eliminó una cuenta permanentemente"),
    AuditAction("role.create", "roles", "Creó un rol"),
    AuditAction("role.update", "roles", "Editó un rol"),
    AuditAction("role.deactivate", "roles", "Desactivó un rol"),
    AuditAction("role.reactivate", "roles", "Reactivó un rol"),
    AuditAction("role.delete", "roles", "Eliminó un rol permanentemente"),
    AuditAction("permission.create", "permissions", "Creó un permiso"),
    AuditAction("permission.update", "permissions", "Editó un permiso"),
    AuditAction("permission.deactivate", "permissions", "Desactivó un permiso"),
    AuditAction("permission.reactivate", "permissions", "Reactivó un permiso"),
    AuditAction("permission.delete", "permissions", "Eliminó un permiso permanentemente"),
    AuditAction("faculty.create", "faculties", "Creó una facultad"),
    AuditAction("faculty.update", "faculties", "Editó una facultad"),
    AuditAction("faculty.deactivate", "faculties", "Desactivó una facultad"),
    AuditAction("faculty.reactivate", "faculties", "Reactivó una facultad"),
    AuditAction("faculty.delete", "faculties", "Eliminó una facultad permanentemente"),
    AuditAction("import.upload", "imports", "Importó un Excel"),
    AuditAction("import.delete", "imports", "Desactivó una importación"),
    AuditAction("import.restore", "imports", "Restauró una importación"),
    AuditAction("import.assign_program", "imports", "Asignó el programa de un estudiante"),
    AuditAction("import.resolve_corhuila", "imports", "Volvió a cruzar CORHUILA con ESE"),
    AuditAction("enrollment.import", "enrollment", "Importó matriculados"),
    AuditAction("course.create", "courses", "Creó un curso"),
    AuditAction("course.delete", "courses", "Eliminó un curso"),
    AuditAction("course.restore", "courses", "Restauró un curso"),
    AuditAction("course.enroll", "courses", "Inscribió estudiantes en un curso"),
    AuditAction("course.remove_student", "courses", "Sacó a un estudiante de un curso"),
)

ACTIONS: dict[str, AuditAction] = {action.code: action for action in _ACTIONS}

DELETION_ACTIONS: dict[str, str] = {
    "account": "user.delete",
    "role": "role.delete",
    "permission": "permission.delete",
    "faculty": "faculty.delete",
}
"""Tipo de ``deletion_log`` → acción de la auditoría."""


def action(code: str) -> AuditAction:
    """La acción del catálogo; un código desconocido es un error de programación."""
    return ACTIONS[code]
