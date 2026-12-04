# API y contratos HTTP

> Actualizado el 2 de diciembre de 2026 (rama `dev`, commit `01fdfdd`).

La especificación OpenAPI está en `/openapi.json` y Swagger UI en `/docs` mientras la API esté en ejecución. Ahí están todos los campos de cada respuesta; este documento resume qué hace cada ruta y quién puede usarla.

## Convenciones

- Todas las rutas, excepto `POST /auth/login`, las de `/auth/password/...` y `GET /health`, requieren `Authorization: Bearer <access_token>`.
- **Roles y permisos:** cada ruta exige un **permiso** (por ejemplo `view_results` o `upload_excel`), y cada rol tiene los suyos en la base. El superadmin los tiene todos siempre. Reactivar y eliminar permanentemente son **solo del superadmin**, aunque otro rol tenga el permiso de gestión. Sin el permiso la respuesta es `403`; sin sesión o con el token vencido, `401`. Los roles y permisos del sistema están en [Seguridad y migraciones](06-seguridad-y-migraciones.md#roles).
- **Eliminar en dos pasos:** `DELETE /{id}` solo desactiva. Lo desactivado se lista en `/inactive`, y el superadmin lo reactiva (`POST /{id}/reactivate`) o lo elimina para siempre (`DELETE /{id}/permanent`). Vale para usuarios, roles, permisos y facultades.
- **Errores:** JSON con `detail` (texto o un objeto con `message`). Los más comunes:

  | Código | Cuándo |
  |---|---|
  | `404` | No existe. |
  | `409` | Conflicto: duplicado o elemento eliminado. |
  | `413` | Archivo de más de 30 MB. |
  | `415` | Tipo de archivo no válido. |
  | `422` | Datos inválidos. |

- **Periodo:** `AAAA-1` o `AAAA-2`, por ejemplo `2026-2`. Algunas rutas aceptan además `all` (todo el histórico).
- **Materias** (las 4 competencias comunes): `lectura_critica`, `competencias_ciudadanas`, `razonamiento_cuantitativo` e `ingles`.
- **Programa:** `program_id` es el id numérico como texto, o `sin-programa` para los estudiantes sin programa.

## Autenticación

| Método y ruta | Función |
|---|---|
| `POST /auth/login` | Body `{"username", "password"}`. Devuelve `access_token`, `token_type`, `expires_in` (segundos) y el perfil. El token dura **8 horas**. Una credencial incorrecta da `401`. |
| `POST /auth/logout` | Revoca el token actual (`204`). |
| `POST /auth/password/code` | **Pública.** Body `{"email"}`. Si es de una cuenta activa, envía al correo un código de 6 dígitos que vence en 15 minutos; un código nuevo anula los anteriores y no se envía otro antes de 60 s. Responde `202` con el correo enmascarado (o avisa si ya se envió uno hace menos de un minuto). **`404`** si el correo no es de una cuenta activa: no se envía nada. `503` si el correo no se pudo enviar. |
| `POST /auth/password/verify` | **Pública.** Body `{"email", "code"}`. Confirma el código sin gastarlo. `422` si no es válido, venció o se gastó; cada fallo cuenta y con 5 el código deja de servir. |
| `POST /auth/password/reset` | **Pública.** Body `{"email", "code", "password"}` (≥ 12 caracteres). Cambia la contraseña, gasta el código y revoca todos los tokens de la cuenta (`204`). |

## Usuarios

| Método y ruta | Función | Acceso |
|---|---|---|
| `GET /users/me` | Perfil propio y `permissions`: los códigos de los permisos activos de su rol (el superadmin, todos). El frontend arma el menú con ellos. | Cualquier usuario. |
| `PATCH /users/me` | Cambiar el correo o el nombre propios. **No** acepta `password` (`422`): la contraseña propia solo se cambia con el código de `/auth/password/...`. Responde como `GET /users/me`. | Cualquier usuario. |
| `GET /users` | Cuentas activas (`offset`, `limit` ≤ 100). Los superadmins solo aparecen para otro superadmin. | `read_users`. |
| `GET /users/inactive` | Cuentas desactivadas. | Superadmin. |
| `POST /users` | Crear una cuenta de cualquier rol activo menos superadmin. Body: `username`, `email`, `full_name`, `password`, `role` y, según el rol, `faculty_ids` o `program_ids`. | Superadmin. |
| `GET /users/{user_id}` | Consultar un perfil. | El propio, o `read_users`. |
| `PATCH /users/{user_id}` | Actualizar un perfil. Con `update_users` se cambian el nombre y el correo de otras cuentas (no de superadmins); usuario, rol y alcance solo los cambia el superadmin. **No** acepta contraseña (`422`). |
| `POST /users/{user_id}/password/code` | Envía el código al correo de esa cuenta (`202`, con el correo enmascarado). No sirve para la propia (`403`). | Superadmin. |
| `POST /users/{user_id}/password/verify` | Body `{"code"}`: el que la persona le dictó. Lo confirma sin gastarlo; `422` si no es válido. | Superadmin. |
| `POST /users/{user_id}/password/reset` | Body `{"code", "password"}`. Cambia la contraseña de esa cuenta y cierra sus sesiones (`204`). | Superadmin. | Según permiso y cuenta objetivo. |
| `DELETE /users/{user_id}` | Desactivar la cuenta y revocar sus tokens (primer paso). | Superadmin. |
| `POST /users/{user_id}/reactivate` | Reactivar una cuenta desactivada. | Superadmin. |
| `DELETE /users/{user_id}/permanent` | Eliminar para siempre una cuenta ya desactivada. Queda constancia en `deletion_log`. | Superadmin. |

Las respuestas traen `role` (código), `role_name`, `faculty_ids`, `program_ids` y `deactivated_at`, y nunca `password` ni `password_hash`.

- **Alcance:** un `decano` lleva al menos una facultad y ningún programa; un `director_programa`, al menos un programa y ninguna facultad; los demás roles, ninguno (`422` si no se cumple). Al cambiar de rol, el alcance anterior se borra.
- Nadie se desactiva ni se elimina a sí mismo, ni cambia su propio usuario, rol o alcance. No se desactiva al último superadmin activo.
- Las contraseñas requieren al menos 12 caracteres. No hay registro público: las cuentas las crea **solo el superadmin**, con el respaldo y la autorización de la institución. El primer superadmin solo se crea con `tasks.ps1 bootstrap`.

## Roles y permisos

Permiso `manage_roles` (por defecto, solo el superadmin). Las rutas `/inactive`, `/reactivate` y `/permanent` son solo del superadmin.

| Método y ruta | Función |
|---|---|
| `GET /roles` | Roles activos con `code`, `name`, `description`, `can_login`, `is_system`, `permission_ids` y `account_count` (cuentas con ese rol, activas o no). |
| `GET /roles/inactive` | Roles desactivados. |
| `POST /roles` | Body `name` (2–80), `description`, `can_login` (por defecto `true`) y `permission_ids`. El `code` sale del nombre (`Coordinador de bienestar` → `coordinador_de_bienestar`) y no se repite (`409`). Responde `201`. |
| `PATCH /roles/{role_id}` | Cambia nombre, descripción, `can_login` o permisos. El código no cambia. Al superadmin solo se le cambian nombre y descripción. |
| `DELETE /roles/{role_id}` | Desactiva el rol: sus cuentas dejan de iniciar sesión. El rol superadmin no se desactiva. |
| `POST /roles/{role_id}/reactivate` | Reactiva el rol. |
| `DELETE /roles/{role_id}/permanent` | Elimina un rol desactivado, que no sea del sistema y sin cuentas. |
| `GET /permissions` | Permisos activos (`code`, `name`, `description`, `is_system`). |
| `GET /permissions/inactive` | Permisos desactivados. |
| `POST /permissions` | Body `name` (2–120) y `description`. El código sale del nombre. Responde `201`. |
| `PATCH /permissions/{permission_id}` | Cambia nombre y descripción; el código no cambia. |
| `DELETE /permissions/{permission_id}` | Desactiva un permiso propio. Los del sistema no se desactivan porque las rutas los revisan. Un permiso desactivado no se puede asignar. |
| `POST /permissions/{permission_id}/reactivate` | Reactiva el permiso. |
| `DELETE /permissions/{permission_id}/permanent` | Elimina un permiso desactivado, que no sea del sistema y que ningún rol tenga. |

## Facultades

Permiso `manage_faculties` (por defecto, solo el superadmin). Las rutas `/inactive`, `/reactivate` y `/permanent` son solo del superadmin.

| Método y ruta | Función |
|---|---|
| `GET /faculties` | Facultades activas con `programs` (`id`, `name`) y `account_count` (decanos vinculados). |
| `GET /faculties/inactive` | Facultades desactivadas. |
| `POST /faculties` | Body `name` (2–150) y `program_ids`. El nombre no se repite sin importar tildes ni mayúsculas (`409`). Un programa pertenece a **una sola** facultad (`409` si ya tiene otra). Responde `201`. |
| `PATCH /faculties/{faculty_id}` | Cambia el nombre o la lista completa de programas. |
| `DELETE /faculties/{faculty_id}` | Desactiva la facultad. |
| `POST /faculties/{faculty_id}/reactivate` | Reactiva la facultad. |
| `DELETE /faculties/{faculty_id}/permanent` | Elimina una facultad desactivada y sin decanos vinculados; sus programas quedan sin facultad. |

## Lectura simple de Excel

`POST /excel/read` (permiso `upload_excel`) recibe `multipart/form-data` con:
- `file`: `.xlsx`, `.xlsm`, `.xls` u `.ods`, de hasta 30 MB;
- `sheet_name`, opcional: si falta, lee la primera hoja.

Devuelve las filas como JSON **sin guardar nada**.

## Importación y consulta de resultados

Importar pide `upload_excel`; consultar, `view_results` (los estudiantes por nivel, `view_students`), salvo donde se indica.

| Método y ruta | Función |
|---|---|
| `POST /excel/dashboard/import` | `multipart/form-data` con `file`, `source` (`ESE` o `CORHUILA`) y `period` (`AAAA-S`), los tres obligatorios. **ESE:** libro con las hojas `BD GEN` y `TD PROGRAMAS`; trae todo el histórico. **CORHUILA:** hoja `Calificaciones` exportada de Moodle; es un archivo por periodo. La nueva importación pasa a ser la activa de su espacio (ESE, o CORHUILA de ese periodo) y la anterior queda histórica. Si el mismo archivo (SHA-256) ya estaba importado, devuelve esa importación; si estaba desactivado, responde `409` y pide restaurarlo. |
| `GET /excel/dashboard/active?source=&period=` | Importación activa de ESE (por defecto) o de CORHUILA en un periodo, con filtros, resumen y auditoría. `404` si no hay ninguna. |
| `GET /excel/dashboard/{import_id}` | Resumen del histórico de ESE: indicadores y programas. Filtros: `year`, `period`, `moment` (1–4), `simulation`, `group`, `test_type`, `presented`, `page` y `page_size` (≤ 50). |
| `GET /excel/dashboard/{import_id}/programs/{program_id}` | Métricas de un programa y sus estudiantes paginados (`search`, `page`, `page_size`), con los mismos filtros. |
| `GET /excel/dashboard/{import_id}/results` | **Resultados con filtros** (módulo CORHUILA; sirve para cualquier carga). Parámetros: `program_id` (incluido `sin-programa`; `404` si no está en la carga), `semester` (`SEMESTRE 5`…, o `sin-semestre`), `search` (≤ 120; cada palabra debe estar en el nombre, el documento, el correo o el programa), `page` y `page_size` (≤ 50). Devuelve `metrics` (programa y semestre, sin la búsqueda), `programs` (promedio por programa), `program_options` y `semester_options` con conteos, y `students`: una fila por estudiante y programa con documento y tipo, semestre, puntajes de las 4 competencias, `average` y `level` (1–4 o `null`). |
| `GET /excel/dashboard/{import_id}/students/{document}` | Historial de un estudiante; `document` acepta el documento o el correo. |
| `GET /excel/dashboard/compare?period=&moment=&program_id=` | **Dashboard principal:** ESE y CORHUILA en un periodo (por defecto, el último cargado). Devuelve cada lado (`ese`, `corhuila`; `null` = "a la espera del archivo"), `filters.periods`, `filters.corhuila_periods`, momentos y programas del periodo, el programa con peor nivel (`worst_program`, uniendo las dos pruebas; y `worst_program_ese` y `worst_program_corhuila`, el más bajo de cada una, con `average_level` y `average`) y la competencia más baja en común. Pide `view_results` **o** `view_programs`. Al decano y al director de programa solo les llegan sus programas (en los lados, los filtros y los hallazgos), y `scope_programs` lista todos los suyos, con o sin resultados; para los demás es `null`. Una prueba cargada sin sus programas llega vacía, no `null`. |
| `GET /excel/dashboard/participation?period=` | **Participación** (`view_participation`): un periodo y, en `periods`, solo los que tienen ESE o CORHUILA **y** matriculados (por defecto, el más reciente; uno que no esté en la lista se cambia por él). Si hay resultados pero ningún periodo con matriculados, `period` es `null` y `has_results` es `true`. Por programa, por programa y en `totals` (total institucional), `total` (todas las pruebas con archivo, sumadas) y `stages` (`M1`, `M2`, `CORHUILA`, `M3`). Cada celda: `expected` (debían presentar según matriculados), `presented` (de ellos, cuántos presentaron en el periodo, en cualquier programa), `missing`, `outside` (presentaron en el programa sin estar en el grupo esperado; no entran en el %), `rate` (%) y `status` (`cumple` ≥ `goal`, `en_riesgo` ≥ `critical`, `critico`). Cada fila trae además `ese` (M1, M2 y M3 sumados), para separar los que faltan en ESE y en CORHUILA. Una prueba sin archivo no viene en `stages`. También `goal` (80), `critical` (60), `stages` (con `loaded`), `periods`, `has_enrollment` y `unmatched_enrollment`. Con alcance (decano y director de programa), todos los programas de la cuenta y solo esos, sin "Sin programa"; `scoped` es `true` y el total se llama "Total de tus programas". |
| `GET /excel/dashboard/participation/missing?period=&test=&program_id=&search=&page=&page_size=` | **Quiénes no presentaron** (`view_participation`): del archivo de matriculados del periodo, los que debían presentar y no presentaron en ningún programa. Una fila por estudiante y programa: `name`, `document_type`, `document`, `program_id`, `program`, `semester`, `tests` (las que le faltan) e `in_trace` (si está en algún archivo de ESE o CORHUILA). Nada más de matriculados. `test`: `all` (por defecto), `ESE`, `M1`, `M2`, `CORHUILA` o `M3`; `search`: nombre o documento (3 letras o más). De 25 en 25 (≤ 50). También `total`, `page`, `total_pages`, `ese` y `corhuila` (pruebas que faltan, sin la búsqueda) y `programs` (los que tienen a alguien que falta). Con alcance, solo sus programas; uno ajeno da `404`. |
| `GET /excel/dashboard/progress?period=` | **Progreso por programa** (`view_programs`): un periodo (por defecto, el último con ESE o CORHUILA) y, por programa, las etapas `M1`, `M2`, `CORHUILA` y `M3`. Cada celda trae `presented`, `not_presented`, `expected` y `absent` (estos dos, `null` sin matriculados del periodo), `average` (el del Dashboard), `level` y `strict_average`. Una etapa sin archivo en el periodo no viene en `stages` ("a la espera"); con archivo pero sin datos del programa, viene `null`. También `stages` (con `loaded` y el semestre que debe presentarla), `periods`, `enrollment_periods`, `has_enrollment`, `scope_programs` y `unmatched_enrollment` (matriculados en programas que aún no están en el catálogo). El decano y el director de programa reciben todos sus programas y solo esos. |
| `GET /excel/dashboard/trace/students?search=&program_id=&year=&period=&stage=&status=&page=&page_size=` | **Trazabilidad por estudiante: lista** (`view_programs`). Todos los estudiantes por páginas (`page_size` 25 por defecto, ≤ 50; una página de más se ajusta a la última). **Primero los de pruebas más recientes** (por el periodo de su última prueba: 2026-2, 2026-1… hacia atrás) y, en el mismo periodo, por nombre. `year` (`2026`) o `period` (`2026-2`) deja a los que tienen alguna prueba en él; `stage` (`M1`, `M2`, `CORHUILA`, `M3`) con `status` (`presented`; `not_presented`, que incluye sin registro; o `pending`, le toca ahora o más adelante) deja a los que están así en esa prueba (sin `stage`, en cualquiera; `stage` sin `status` no filtra); `periods` trae los periodos con pruebas para el filtro. `search` (3 letras o más; con menos no filtra) busca en nombre, documento y correo; `program_id` deja los de un programa. Cada `item` trae `student_id`, nombre, documento con su tipo, programas, cuántas pruebas, la más reciente, `current_period` y `current_semester` (matriculados) y `stages` (M1, M2, CORHUILA y M3, como en el detalle). También `total`, `page`, `page_size`, `total_pages` y `programs` para el filtro. Con alcance, solo estudiantes con alguna prueba en sus programas. |
| `GET /excel/dashboard/trace/students/{student_id}` | **Un estudiante:** `current` (periodo, semestre y programa del archivo de matriculados más reciente donde está), `next_stage`, `stages` (M1, M2, CORHUILA y M3 con `status`: `presented`, `not_presented`, `missing`, `current` o `upcoming`) y `evaluations` en orden (periodo, etapa y momento, `semester` con `semester_source` `archivo` o `matriculados`, programa, si presentó, promedio, nivel y las 4 competencias con puntaje y nivel). El Momento 4 del histórico sale en `evaluations`, pero no es etapa. `404` si no existe o no está en el alcance (prueba o matrícula en sus programas). |
| `GET /excel/dashboard/progress/{program_id}` | Un programa periodo a periodo (del más antiguo al más reciente), con las mismas celdas y `loaded` por periodo. `404` si el programa no existe o no está en el alcance de la cuenta. |
| `GET /excel/dashboard/students` | **Estudiantes por nivel:** todos los de los Excel (ESE y CORHUILA juntos), cada uno con un nivel. Parámetros: `period` (por defecto el último; `all` = histórico), `level` (`1`–`4` o `sin-resultado`), `program_id`, `search`, `page` y `page_size` (≤ 50). Devuelve `groups` (conteo por nivel), `periods`, `programs` y `students`, que trae los niveles por competencia, el promedio y de qué periodo y prueba sale el nivel; en los sin resultado, `missed_tests` (`ESE M1`, `CORHUILA`…) y `missed_period` dicen qué prueba no presentaron y en qué periodo. El decano y el director de programa solo reciben las filas de sus programas: los grupos, `programs` y los totales salen ya filtrados, y un `program_id` ajeno devuelve la lista vacía. |
| `GET /excel/dashboard/program-lookup?document=&email=&full_name=` | Busca en el histórico de ESE a un estudiante y su programa actual (documento → nombre completo → correo). |

**Estados de una importación:**

| Estado | Significado |
|---|---|
| `PROCESSING`, `VALIDATED` | Transitorios, mientras se procesa. |
| `ACTIVE` | La que se consulta en su espacio. |
| `HISTORICAL` | Reemplazada por una más reciente. |
| `FAILED` | La validación falló (`422` al importar). Ningún resultado parcial reemplaza a la activa. |
| `DELETED` | Solo en el listado administrativo, cuando la importación tiene `deleted_at`. |

La respuesta de importación y de `active` incluye `source_audit` con la auditoría frente a `TD PROGRAMAS` y la calidad de datos (`data_quality`). El detalle está en el [flujo del dashboard](09-flujo-dashboard-academico.md).

## Revisión de programas (CORHUILA)

Ver la lista pide `view_results`; asignar el programa y recalcular el cruce, `manage_corhuila_programs`.

| Método y ruta | Función |
|---|---|
| `GET /excel/dashboard/review/without-program?period=` | Estudiantes de CORHUILA "sin programa" (no encontrados en matriculados del periodo ni en ESE). |
| `GET /excel/dashboard/catalog/programs` | Programas activos para asignar a mano. |
| `PUT /excel/dashboard/review/students/{student_id}/program` | Body `{"program_id": n}` (o `null` para quitarlo). La asignación manual manda sobre matriculados y ESE. |
| `POST /excel/dashboard/corhuila/resolve` | Vuelve a cruzar todas las filas de CORHUILA con matriculados y con el histórico de ESE. |

**Cómo se resuelve el programa de una fila de CORHUILA** (orden de prioridad):

1. `MANUAL`: asignado a mano. Siempre manda.
2. `MATRICULADOS`: la fila es de un matriculado del mismo periodo, por **documento** o por **nombre completo y uno de los dos correos** de la misma persona. Toma también el documento (tipo y número) y el semestre. Con doble programa, el resultado cuenta en los dos.
3. `ESE`: el programa de su registro de ESE más reciente.
4. `SIN_PROGRAMA`: por revisar.

## Matriculados (solo superadmin)

El archivo oficial de matriculados de cada periodo. Pide `manage_enrollment`, que solo tiene el superadmin; los demás roles reciben `403`.

| Método y ruta | Función |
|---|---|
| `POST /enrollment/import` | `multipart/form-data` con `file` (`.xlsx`, `.xlsm`, `.xls` u `.ods`, hasta 30 MB) y `period` (`AAAA-S`). Columnas obligatorias: `PROGRAMA`, `IDENTIFICACION`, `NOMBRES` y `APELLIDOS` (`422` si falta alguna). Si trae `COD_PERIODO` (`20262`), debe coincidir con `period` (`422`). Reemplaza la carga anterior del periodo, que queda `REPLACED` y pierde sus filas; el mismo archivo que la activa da `409`. Responde `201` con `rows`, `students`, `double_program`, `rejected`, `duplicates`, `replaced_previous` y `corhuila_rows_updated` (filas de CORHUILA que cambiaron con el nuevo cruce). |
| `GET /enrollment/records` | Filas de un periodo (por defecto, el más reciente) con todas sus columnas. Filtros: `period`, `program` (la clave de `filters.programs`), `semester`, `document_type`, `gender`, `stratum` y `search` (nombre, documento, código o correo); `page` y `page_size` (≤ 200). Devuelve `uploads` (la carga activa de cada periodo), `filters` con conteos, `items`, `filtered_total` y `filtered_students`. |

## Histórico y administración de importaciones

La lista de vigentes pide `view_history` (directivo, director de currículo y superadmin). Lo demás pide `manage_imports` (solo lo tiene el superadmin); restaurar es solo del superadmin.

| Método y ruta | Función |
|---|---|
| `GET /excel/dashboard/imports?limit=` | Importaciones no desactivadas (`view_history`): el Histórico de solo consulta. |
| `GET /excel/dashboard/admin/imports?limit=` | Historial completo; las desactivadas aparecen como `DELETED`, con `deleted_at`, `deleted_by`, `restored_at` y `restored_by`. |
| `DELETE /excel/dashboard/imports/{import_id}` | Desactivación lógica de una importación `ACTIVE`, `HISTORICAL` o `FAILED`. Guarda quién y cuándo. |
| `POST /excel/dashboard/imports/{import_id}/restore` | Restaura una desactivada. Vuelve a ser la activa si su espacio no tiene otra; si no, queda `HISTORICAL`. Las fallidas siguen fallidas. Devuelve `status`, `activated` y `message`. |

## Cursos

Consultar pide `view_courses`; crear, inscribir, quitar y eliminar, `manage_courses`. Ver y habilitar los eliminados es solo del superadmin.

| Método y ruta | Función |
|---|---|
| `GET /courses` | Cursos activos agrupados en los 4 niveles. Cada nivel trae `available_students` por materia (cuántos tienen ese nivel en el último periodo), además de `periods` y `competencies`. |
| `POST /courses` | Crea un curso. Body: `name` (3–150), `level` (1–4), `competency`, `description` (10–2000) y `methodology` (10–2000). El nombre no se repite en el mismo nivel y materia: si existe, `409`; si está eliminado, el `409` pide que el administrador lo habilite. |
| `DELETE /courses/{course_id}` | **Eliminación lógica:** conserva el curso y sus inscripciones y guarda quién y cuándo. Devuelve el curso. |
| `GET /courses/{course_id}/students` | Inscritos, con documento, correo, programa, nivel y periodo al inscribirse, y nivel actual en la materia. También funciona con un curso eliminado (auditoría). |
| `POST /courses/{course_id}/enroll` | Body `{"period": "2026-2" \| "all" \| null}`. Inscribe a **todos los que tienen el nivel del curso en su materia** en ese periodo, sin repetir. Devuelve `added`, `already_enrolled` y `level_students`. `409` si el curso está eliminado. |
| `DELETE /courses/{course_id}/students/{student_id}` | Quita a un estudiante del curso (`204`). |
| `GET /courses/deleted` | **Solo superadmin.** Cursos eliminados con toda su información y auditoría. |
| `POST /courses/{course_id}/restore` | **Solo superadmin.** Habilita un curso eliminado con sus inscripciones y guarda quién y cuándo. |

## Sistema (solo con `view_system`)

Hoy solo el superadmin tiene `view_system`. Un middleware (`modules/system/middleware.py`) mide **todas** las peticiones: método, plantilla de la ruta, rol de la cuenta (`anonimo` sin sesión), código, tiempo y bytes. Se suma en memoria y se guarda cada minuto por hora en `service_metrics`, que conserva 90 días.

| Método y ruta | Descripción |
|---|---|
| `GET /system/usage?range=24h` | **Consumo de servicios.** `range`: `24h` (por defecto), `7d`, `30d` o `90d`; otro valor da `422`. Primero guarda lo pendiente. Devuelve `totals` (peticiones, tiempo medio, 5xx, 4xx, tasa de 5xx y bytes), `slowest_service`, `services` (por servicio: peticiones, `share`, `avg_ms`, `p95_ms` y `p95_label` desde el histograma —`null` = más de 5 s—, `max_ms`, errores, bytes, `needs_support` y `reasons`), `timeline` (por hora en 24 h y 7 días, por día en 30 y 90; con `granularity`), `slow_routes` (las 10 de mayor tiempo medio), `roles` y `thresholds` (`slow_p95_ms` 2000 y `server_error_rate` 0,05). Fechas en UTC. |
| `GET /system/status` | **Estado del sistema.** `api` (encendida desde, tiempo, memoria, CPU, hilos, PID y Python), `host` (CPU, núcleos, memoria y disco, con `psutil`), `database` (si responde y en cuánto, versión, conexiones abiertas y máximas, pool de la API, tamaño y las 10 tablas más grandes; con otra base que no sea MySQL esos datos van vacíos), `cache` (entradas, aciertos y fallos del dashboard), `mail` (`smtp` y si responde, u `outbox`), `metrics` (pendientes en memoria, último guardado, filas, desde cuándo y días que se conservan) y `warnings`. Tarda unos 250 ms porque mide la CPU. |

## Auditoría (solo con `view_audit`)

Hoy solo el superadmin tiene `view_audit`. Los servicios anotan en `audit_log` cada inicio de sesión (también los fallidos, con el motivo), los códigos y cambios de contraseña y todo lo que cambia datos (cuentas, roles, permisos, facultades, importaciones, matriculados y cursos), en la misma transacción que el cambio. Las consultas no se anotan. Nunca se guardan contraseñas, códigos ni tokens. Se conserva 2 años.

La IP y el navegador salen de `X-Client-IP` y `X-Client-Agent` cuando la petición llega desde una dirección de `TRUSTED_PROXIES` (el front en PHP; por defecto `127.0.0.1,::1`); si no, de la conexión.

| Método y ruta | Descripción |
|---|---|
| `GET /audit` | Acciones de la más reciente a la más antigua. `offset` y `limit` (50 por defecto, hasta 200). Filtros: `since` y `until` (ISO 8601), `actor` (id o `none` para las acciones sin cuenta), `module`, `action` (un código del catálogo; otro valor da `422`), `failed_only` y `q` (nombre, "sobre qué" o IP). Devuelve `items` (fecha en UTC, quién con su rol y el nombre del rol, `action_label`, `module_label`, sobre qué, `success`, `changes` con `field`/`before`/`after`, `info`, `ip`, `browser` y `user_agent`), `total`, `offset` y `limit`. |
| `GET /audit/summary` | `events_24h`, `failed_24h`, `failed_logins_24h`, `most_active_7d`, `bursts` (5 o más intentos fallidos de un mismo usuario o IP en 15 minutos, en 24 horas), `modules` (con sus `actions`) y `actors` para los filtros, `retention_days`, `oldest_at` y `generated_at`. |

## Estado

`GET /health` no requiere autenticación ni consulta MySQL. Responde `{"status":"ok"}`, lo que indica que la aplicación atiende, no que la base esté disponible.
