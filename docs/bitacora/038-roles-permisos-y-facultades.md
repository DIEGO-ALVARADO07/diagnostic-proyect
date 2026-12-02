# 038. Roles y permisos en la base, facultades y eliminación en dos pasos

**Fecha:** 2 de diciembre de 2026
**Fase:** Roles 1a (backend)
**Rama de código:** `dev` (commit `01fdfdd`)

## Por qué

El sistema tenía tres roles fijos en el código (`superadmin`, `instructor` y `estudiante`) y cada ruta revisaba el nombre del rol. La institución necesita más perfiles, de solo lectura y limitados a una facultad o a unos programas:

| Rol | Qué necesita |
|---|---|
| Superadmin | Todo, y más adelante módulos técnicos (carga y consumo del servicio). |
| Directivo (rector, vicerrector…) | Ver todos los módulos menos los de administración, sin cambiar nada. |
| Director de currículo | Lo mismo que el instructor: solo cambia el nombre. |
| Decano | Ver Programas y Estudiantes de los programas de sus facultades. |
| Director de programa | Ver Programas y Estudiantes de sus programas (puede tener varios). |

El estudiante se queda como rol "invitado": no inicia sesión, solo sirve para marcar registros.

El usuario pidió además que roles y permisos se guarden en la base (`roles` — `role_permissions` — `permissions`), que el superadmin pueda crearlos, editarlos, desactivarlos o eliminarlos, y que **eliminar sea en dos pasos** en todo el sistema.

El cambio se hace por pasos. Este es el **1a: solo el backend**. Las pantallas de administración son el 1b.

## Qué cambió

### Roles y permisos en tablas

| Tabla | Contenido |
|---|---|
| `permissions` | `code` único (por ejemplo `view_results`), nombre, descripción, `is_system` y estado. |
| `roles` | `code` único, nombre, descripción, `can_login`, `is_system` y estado. |
| `role_permissions` | Qué permisos tiene cada rol. |

- Hay 18 permisos del sistema (`PermissionCode`) y 6 roles del sistema (`RoleCode`). Los dos catálogos están en `modules/security/catalog.py`. La migración guarda su propia copia, y una prueba revisa que coincidan.
- `api_users.role` sigue guardando el código, pero ahora es llave foránea de `roles.code`.
- **El superadmin tiene siempre todos los permisos**, sin consultar la tabla. Así nadie puede quitarle el acceso por error.
- Cada ruta exige un permiso con `require_permission(PermissionCode.X)`, o ser superadmin con `require_superadmin`. `require_roles` desapareció.
- Para iniciar sesión, la cuenta y su rol deben estar activos y el rol debe tener `can_login` (`can_log_in`).

| Rol | Permisos iniciales |
|---|---|
| `superadmin` | Todos. |
| `directivo` | `view_results`, `view_programs`, `view_students`, `view_courses`, `view_history` y su perfil. |
| `director_curriculo` | Los del instructor: ver resultados, programas, estudiantes y cursos, `manage_courses`, `upload_excel`, `manage_corhuila_programs`, `view_history`, `read_users`, `update_users` y su perfil. |
| `decano` y `director_programa` | **Solo su perfil.** Verán Programas y Estudiantes cuando esas pantallas filtren por su alcance (paso 4); así nadie ve datos fuera de su alcance mientras tanto. |
| `estudiante` | Ninguno; no inicia sesión. |

Rutas nuevas: `/roles` y `/permissions` (permiso `manage_roles`). El código de un rol o permiso nuevo sale de su nombre (`Coordinador de bienestar` → `coordinador_de_bienestar`) y no cambia después.

Roles y permisos del sistema están protegidos:

- el rol superadmin no se desactiva y sus permisos no se editan;
- los permisos del sistema no se desactivan, porque las rutas los revisan;
- ningún rol ni permiso del sistema se elimina para siempre;
- a todos se les puede cambiar el nombre.

### Facultades y alcance de las cuentas

Las facultades no vienen en los archivos. El superadmin las crea en `/faculties` (permiso `manage_faculties`) y les asigna programas.

| Tabla | Contenido |
|---|---|
| `faculties` | Nombre único (sin importar tildes ni mayúsculas), quién la creó y estado. |
| `faculty_programs` | Programa → facultad. Un programa pertenece a una sola facultad. |
| `account_faculties` | Facultades de cada decano. |
| `account_programs` | Programas de cada director de programa. |

Al crear o editar una cuenta se envían `faculty_ids` o `program_ids`. Las reglas:

- un decano lleva al menos una facultad y ningún programa;
- un director de programa, al menos un programa y ninguna facultad;
- los demás roles no llevan alcance;
- al cambiar de rol, el alcance anterior se borra.

### Eliminar en dos pasos

`DeactivationMixin` (`core/orm.py`) añade `is_active`, `deactivated_at` y `deactivated_by_user_id` a cuentas, roles, permisos y facultades.

1. `DELETE /{id}` **desactiva**: el registro se conserva con quién y cuándo.
2. `GET /inactive` lista lo desactivado. Solo el superadmin puede **reactivar** (`POST /{id}/reactivate`) o **eliminar para siempre** (`DELETE /{id}/permanent`).

La eliminación permanente solo procede sobre algo desactivado y sin uso:

- un rol sin cuentas;
- un permiso que ningún rol tenga;
- una facultad sin decanos;
- una cuenta que no sea la propia.

Cada una queda en la tabla nueva `deletion_log` (módulo `modules/audit`): tipo, id, nombre, quién y cuándo. El frontend pedirá confirmación en cada paso (1b).

### Errores del dominio, sin HTTP

`core/exceptions.py` suma `DomainError` y sus hijos `NotFoundError`, `ConflictError`, `ForbiddenError`, `InvalidDataError` y `AuthenticationError`. Los servicios ya no saben de códigos HTTP: el manejador de `app/__init__.py` elige 404, 409, 403, 422 o 401 (este con `WWW-Authenticate: Bearer`). El formato `{"detail": ...}` no cambia.

Los usan seguridad, roles y facultades. Excel, cursos y matriculados siguen con `ApplicationError`, y se pasarán en la refactorización.

### Otros cambios

- `ExcelService.validate_upload` y `read` ya no reciben la cuenta: el permiso lo revisa la ruta.
- `migrations/runner.py` usa una copia fija de las tablas de `0001` para adoptar bases antiguas, porque los modelos de hoy ya apuntan a `roles`.
- `scripts/reset_db.py` vacía también `account_programs`, `faculty_programs` y `account_faculties`, y conserva roles, permisos, facultades y `deletion_log`.
- Frontend: solo el cambio de nombre.
  - El menú del instructor pasa a `director_curriculo`.
  - Crear cuenta ofrece Directivo y Director de currículo.
  - Usuarios filtra por todos los roles y muestra `role_name`.
  - Directivo, decano y director de programa ven por ahora solo Mi perfil; su menú llega en el paso 2.

## Migración `0014_roles_and_faculties`

| Paso | Qué hace |
|---|---|
| 1 | Crea `permissions`, `roles` y `role_permissions` y les carga los datos del sistema. |
| 2 | Cambia `instructor` por `director_curriculo`. Si encuentra un rol desconocido, **aborta** sin tocar nada. |
| 3 | `api_users.role` pasa a `String(30)` con llave foránea `fk_api_users_role`, y gana `deactivated_at` y `deactivated_by_user_id`. |
| 4 | Crea `faculties`, `faculty_programs`, `account_faculties`, `account_programs` y `deletion_log`. |

**Hay que respaldar antes:** cambia el rol de las cuentas.

```powershell
.\tasks.ps1 backup -Label antes-0014
.\tasks.ps1 migrate
```

El `downgrade` borra las tablas nuevas, devuelve `director_curriculo` a `instructor` y pasa los demás roles nuevos a `estudiante`.

## Verificación

- Pruebas del backend: **197 OK** (antes 167). Nuevas:
  - `test_roles.py`: catálogo igual al de la migración, códigos desde el nombre, ciclo de vida de roles y permisos, y protección de los del sistema.
  - `test_faculties.py`: nombres únicos, un programa en una sola facultad, eliminación en dos pasos y bloqueo con decanos.
  - `tests/support.py`: `required_access` lee qué permiso exige cada ruta.
- `test_auth.py`, `test_courses.py`, `test_dashboard.py`, `test_enrollment.py` y `test_excel.py` revisan el permiso de cada ruta.
- La migración se probó en SQLite: subir, comparar con los modelos y bajar.
- **MySQL local:** respaldo `antes-0014` y migración aplicados el 2 de diciembre. Quedaron 6 roles, 18 permisos y 41 asignaciones; la cuenta de instructor pasó a `director_curriculo` y conserva el inicio de sesión y los mismos permisos. El superadmin entra igual.
- **Pendiente:** probar en el navegador.
