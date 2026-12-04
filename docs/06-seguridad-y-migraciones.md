# Seguridad y migraciones

## Contraseñas y sesiones

- Las contraseñas de cuentas se guardan con PBKDF2-HMAC-SHA256, salt aleatorio y 600 000 iteraciones. No se almacenan en texto claro.
- El login produce un token aleatorio opaco. En la tabla solo se conserva su hash SHA-256, vencimiento y estado de revocación.
- El token vence a las 8 horas. Logout, desactivación de cuenta y cambio de contraseña con código revocan tokens.
- **Nadie cambia su propia contraseña desde la aplicación.** Se pide un código de 6 dígitos al correo registrado (`/auth/password/code`), se confirma (`/verify`) y con él se pone la nueva (`/reset`). Solo se guarda el hash del código (tabla `password_codes`); vence en 15 minutos, se gasta al usarlo, admite 5 intentos fallidos y uno nuevo anula los anteriores. Si el correo no es de una cuenta activa se avisa (`404`) y no se envía nada; decisión del usuario, aunque así se puede saber qué correos están registrados (aplicación interna). El superadmin no escribe contraseñas: en Usuarios → Editar, **Cambiar contraseña** envía el código al correo de esa persona, ella se lo dicta y con el código verificado se pone la nueva (`/users/{id}/password/code`, `/verify` y `/reset`; no para su propia cuenta).
- El correo sale por SMTP (`core/mailer.py`, variables `SMTP_*` de `core/.env`). Sin `SMTP_HOST`, se guarda como `.eml` en `outbox/` y no sale.
- Las respuestas de usuario no incluyen contraseña ni hash.
- El acceso a endpoints protegidos usa `Authorization: Bearer <access_token>`. Sin token o con uno inválido o vencido, la API responde `401` con la cabecera `WWW-Authenticate: Bearer`; sin permisos, `403`.

## Roles

| Rol (`code`) | Nombre | Inicia sesión | Permisos |
|---|---|:---:|---|
| `superadmin` | Super administrador | Sí | **Todos**, siempre (no depende de la tabla). |
| `directivo` | Directivo (rector, vicerrector…) | Sí | Solo lectura: `view_results`, `view_participation`, `view_programs`, `view_students`, `view_courses` y `view_history`. |
| `director_curriculo` | Director de currículo (**antes `instructor`**) | Sí | Los mismos que tenía el instructor: ver resultados, programas, estudiantes y cursos, `manage_courses`, `upload_excel`, `manage_corhuila_programs`, `view_history`, `read_users` y `update_users`; desde `0020`, también `view_participation`. |
| `decano` | Decano | Sí | `view_participation`, `view_programs` y `view_students`: Participación, Trazabilidad y Estudiantes, limitados en la API a los programas de **sus facultades** activas. |
| `director_programa` | Director de programa | Sí | Igual que el decano, limitado a **sus programas** (puede tener varios). |
| `estudiante` | Estudiante | **No** | Ninguno. Es un rol "invitado" que solo sirve para marcar registros; no inicia sesión. |

Todos los roles que inician sesión tienen además `read_own_profile` y `update_own_profile`.

Los roles y permisos viven en la base: `roles` — `role_permissions` — `permissions`. La migración `0014` crea los del sistema (marcados `is_system`), y el superadmin puede crear roles y permisos nuevos, cambiar los permisos de cada rol y desactivarlos. Cada ruta de la API exige un permiso (`require_permission`), uno de varios (`require_any_permission`) o ser superadmin (`require_superadmin`), y lo revisa en la base en cada petición.

**Alcance:** `modules/faculties/scope.py` (`program_scope`) dice qué programas ve una cuenta. Decano: los de sus facultades activas; director de programa: los suyos; los demás roles: todos. Un decano sin facultades no ve ninguno. Hoy lo aplican `GET /excel/dashboard/compare`, `GET /excel/dashboard/progress` (con su detalle por programa) `GET /excel/dashboard/trace/students` (búsqueda y detalle) y `GET /excel/dashboard/students` (Estudiantes por nivel).

**Para iniciar sesión** la cuenta debe estar activa, y su rol también, con `can_login`. Desactivar un rol corta el acceso de todas sus cuentas.

### Permisos del sistema

| Permiso | Permite |
|---|---|
| `view_results` | Dashboard, ESE y CORHUILA. |
| `view_programs` | Trazabilidad (Progreso por programa y Por estudiante). Al decano y al director de programa la API les devuelve solo sus programas. |
| `view_students` | Módulo Estudiantes. |
| `view_courses` | Cursos por nivel y sus estudiantes. |
| `manage_courses` | Crear cursos, inscribir estudiantes y eliminar cursos. |
| `upload_excel` | Subir los archivos de ESE y CORHUILA. |
| `manage_corhuila_programs` | Asignar a mano el programa de un estudiante de CORHUILA y recalcular el cruce. |
| `view_history` | Histórico de solo consulta: Excel cargados (sin los desactivados) y cuál está activo. |
| `manage_imports` | Ver todas las importaciones y desactivarlas. |
| `manage_enrollment` | Subir y consultar el archivo de matriculados. |
| `read_users`, `update_users`, `create_users`, `delete_users` | Ver, editar, crear y desactivar cuentas. Crear y desactivar son además solo del superadmin. |
| `manage_roles` | Crear, editar y desactivar roles y permisos. |
| `manage_faculties` | Crear facultades y asignarles programas. |
| `view_participation` | Participación: por programa, cuántos debían presentar ESE y CORHUILA, cuántos lo hicieron y el %. Superadmin, directivo y director de currículo (migración `0020`); el decano y el director de programa, con sus programas (`0021`). |
| `view_system` | Módulo Sistema: consumo de los servicios y estado del servidor. Solo el superadmin (migración `0018`). |
| `view_audit` | Sistema → Auditoría: quién hizo qué. Solo el superadmin (migración `0019`). |
| `read_own_profile`, `update_own_profile` | Consultar y editar los datos propios. |

Los permisos del sistema no se desactivan ni se eliminan (las rutas los revisan), pero se les puede cambiar el nombre. Su código nunca cambia.

### Cuentas y alcance

- Solo el **superadmin** crea cuentas, con el respaldo y la autorización de la institución (ver los términos de uso en el [Manual de administrador](manuales/03-manual-de-administrador.md)). No hay registro público ni endpoint para crear o promover superadmins: el primero se crea con `tasks.ps1 bootstrap`.
- Con `update_users` se cambian el nombre y el correo de otras cuentas, nunca de un superadmin. Usuario, rol, contraseña y alcance solo los cambia el superadmin.
- **Facultades:** el superadmin las crea (`faculties`) y les asigna programas (`faculty_programs`; un programa pertenece a una sola facultad). Un decano se vincula a una o más facultades (`account_faculties`); un director de programa, a uno o más programas (`account_programs`). Los demás roles no llevan alcance.
- Nadie se desactiva ni se elimina a sí mismo. No se puede desactivar al último superadmin activo.

### Eliminar en dos pasos

| Paso | Quién | Efecto |
|---|---|---|
| Desactivar (`DELETE /{id}`) | Quien tenga el permiso de gestión (en usuarios, el superadmin) | Marca `is_active = false`, `deactivated_at` y `deactivated_by_user_id`. El registro sigue en la base. |
| Reactivar (`POST /{id}/reactivate`) | Superadmin | Lo vuelve a activar. |
| Eliminar permanentemente (`DELETE /{id}/permanent`) | Superadmin | Borra la fila. Solo sobre algo ya desactivado y sin uso: un rol sin cuentas, un permiso que ningún rol tiene, una facultad sin decanos. Los roles y permisos del sistema nunca se eliminan. Queda constancia en `deletion_log` (tipo, id, nombre, quién y cuándo). |

Aplica a usuarios, roles, permisos y facultades. El frontend pide confirmación antes de cada paso.

## Configuración secreta

`core/.env` **no se versiona** (lo excluye el `.gitignore`; la plantilla es `core/.env.example`). `core/config.py` busca `APP_MASTER_KEY`. Si los valores de usuario o contraseña MySQL están cifrados en `core/.env`, Fernet los descifra al cargar configuración. La clave maestra debe recibirse por un canal seguro y exportarse localmente; nunca debe añadirse a Git o a los documentos.

Las variables `BOOTSTRAP_SUPERADMIN_*` se usan solo durante el aprovisionamiento inicial. Quitarlas de la terminal después del bootstrap no elimina la cuenta creada en MySQL.

## Migraciones activas

- Las migraciones viven en `back/api-reader-excel/migrations/` (antes en `modules/security/migrations/`; las revisiones no cambiaron, así que las bases existentes siguen siendo válidas). `alembic.ini` apunta a esa carpeta.
- Todos los modelos (seguridad y académicos) comparten la base declarativa `core.orm.Base`.
- Alembic guarda la revisión aplicada en `alembic_version`.
- El servidor no migra ni crea tablas automáticamente: migrar es un paso operativo explícito.

| Revisión | Contenido |
|---|---|
| `0001_security_tables` | `api_users`, `api_access_tokens` y sus índices. |
| `0002_academic_dashboard` | Esquema del dashboard: importaciones, estudiantes, programas, alias, resultados, referencia de `TD PROGRAMAS` y la fila única `excel_dashboard_state`. |
| `0003_soft_delete_excel_imports` | `excel_imports.deleted_at` para desactivación lógica. |
| `0004_unify_programs` | Fusiona programas cuyo nombre solo difiere en tildes, mayúsculas o espacios: conserva el de menor id, reasigna resultados y alias, guarda cada nombre como alias y hace **único** `academic_programs.normalized_key`. |
| `0005`–`0011` | Prueba, periodo y momento; identidad por correo y luego por documento; programa manual; cursos y auditoría de eliminar y restaurar. Detalle en [Instalación y operación](03-instalacion-y-operacion.md). |
| `0012_enrollment_records` | Tablas de matriculados: `enrollment_uploads` (una carga activa por periodo) y `enrollment_records` (una fila por estudiante y programa, con todas las columnas del archivo). |
| `0013_enrollment_matching` | `academic_students.document_type` y la tabla `academic_result_programs` (los programas extra de un resultado, para el doble programa). |
| `0015_scoped_programs` | Da `view_programs` a `decano` y `director_programa`, si el rol existe y aún no lo tiene. |
| `0016_scoped_students` | Da `view_students` a `decano` y `director_programa`, igual que la anterior. |
| `0017_password_codes` | Tabla `password_codes`: el hash de cada código para cambiar la contraseña, su vencimiento, intentos y uso. |
| `0018_service_metrics` | Tabla `service_metrics` (consumo de la API por hora, ruta, método y rol, con histograma de tiempos) y el permiso de sistema `view_system`, asignado al superadmin. |
| `0019_audit_log` | Tabla `audit_log` (quién hizo qué: cuenta, copia del nombre y del rol, acción, módulo, sobre qué, resultado, cambios, IP y navegador) con los registros de `deletion_log` copiados, y el permiso de sistema `view_audit`, asignado al superadmin. |
| `0020_view_participation` | Permiso de sistema `view_participation` (Participación), asignado al superadmin, al directivo y al director de currículo si existen. No crea tablas. |
| `0021_scoped_participation` | Da `view_participation` a `decano` y `director_programa`, si el rol existe y aún no lo tiene. |
| `0014_roles_and_faculties` | Tablas `permissions`, `roles` y `role_permissions` con los datos del sistema; `instructor` pasa a `director_curriculo` (aborta si encuentra un rol desconocido); `api_users.role` pasa a ser llave foránea de `roles.code` y gana `deactivated_at` y `deactivated_by_user_id`; tablas `faculties`, `faculty_programs`, `account_faculties`, `account_programs` y `deletion_log`. |

### Base nueva

1. Crear la base/schema MySQL por separado.
2. `.\tasks.ps1 bootstrap` desde `back/api-reader-excel`: aplica las migraciones y crea el primer superadmin.
3. `.\tasks.ps1 run`.

### Aplicar migraciones en una base existente

```powershell
$env:APP_MASTER_KEY = "<clave>"   # si core\.env va cifrado
.\tasks.ps1 migrate               # equivale a: python -m migrations
```

Ejecútalo antes de arrancar una versión nueva de la API. No ejecutes el bootstrap solo para migrar, y no uses `alembic upgrade head` directamente: el comando del proyecto valida antes las bases antiguas.

Si existe una base legacy con las dos tablas de seguridad y sin historial Alembic, el servicio (`migrations/runner.py`, `DatabaseMigrationService`) exige que coincidan con los modelos. Entonces marca `0001_security_tables` y continúa hasta la última revisión. Si la seguridad está incompleta, difiere de los modelos o ya hay tablas académicas sin historial en esa base legacy, aborta sin marcarla. Un esquema académico sin las tablas legacy de seguridad no se adopta automáticamente: respáldalo y revísalo antes de migrar.

**Antes de `0004` haz una copia de seguridad**: fusiona datos. En MySQL los cambios de índice confirman la transacción de forma implícita; si fallara la creación del índice único, la fusión ya estaría aplicada (es correcta por sí misma) y basta con revisar el error y reintentar.

La importación registra contenido personal de estudiantes (documento, nombre, correo y filas fuente) en MySQL para habilitar búsquedas e historial. El archivo de **matriculados** guarda además teléfonos, género, estrato y fecha de nacimiento: la API solo los entrega al superadmin (`/enrollment/*`) y el resto de pantallas solo reciben el programa, el semestre y el tipo y número de documento. El Excel binario no se persiste. Restringe el acceso a la base, las copias de seguridad y los snapshots de acuerdo con las políticas de datos de la institución; los logs no incluyen payload ni datos personales.

### Reversión

| Revisión | Efecto del `downgrade` |
|---|---|
| `0021_scoped_participation` | Quita esas dos asignaciones. |
| `0020_view_participation` | Quita `view_participation` y sus asignaciones. |
| `0019_audit_log` | Quita `view_audit` (y sus asignaciones) y borra la auditoría. `deletion_log` no cambia. |
| `0018_service_metrics` | Quita `view_system` (y sus asignaciones) y borra el consumo guardado. |
| `0017_password_codes` | Borra la tabla de códigos (los códigos pendientes dejan de servir). |
| `0016_scoped_students` | Quita `view_students` al decano y al director de programa. |
| `0015_scoped_programs` | Quita `view_programs` al decano y al director de programa. |
| `0014_roles_and_faculties` | Borra roles, permisos, facultades, vínculos y `deletion_log`. `director_curriculo` vuelve a `instructor`; directivos, decanos, directores de programa y los roles creados a mano pasan a `estudiante`. Se pierden los permisos personalizados y quién desactivó cada cuenta. |
| `0013_enrollment_matching` | Quita el tipo de documento y los programas extra: el doble programa deja de contar en el segundo programa. |
| `0012_enrollment_records` | Elimina las tablas de matriculados y sus cargas. |
| `0004_unify_programs` | Solo vuelve al índice no único. **No separa** los programas fusionados (cada resultado conserva su `program_name_raw`). |
| `0003_soft_delete_excel_imports` | Quita `deleted_at`: los registros desactivados dejan de estar marcados y podrían volver a aparecer. |
| `0002_academic_dashboard` | Elimina las tablas académicas y sus snapshots. |
| `0001_security_tables` | Elimina usuarios y tokens. |

Son operaciones destructivas: requieren una copia verificada y aprobación operativa, y no deben usarse para corregir una importación.
