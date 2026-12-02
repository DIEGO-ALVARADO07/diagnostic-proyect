# Organización modular de la API

La API está organizada como un monolito modular: `modules/security` contiene autenticación, roles, permisos y gestión de usuarios; `modules/excel` contiene el procesamiento de hojas de cálculo. `core` conserva la configuración y la persistencia compartidas (`orm.Base`, sesión por petición, errores), `migrations` versiona el esquema completo con Alembic, `api` ensambla los routers y `app` crea la aplicación. Esta separación permite añadir módulos sin convertirlos todavía en servicios independientes.

La guía de integración de la aplicación PHP está en [`front/README.md`](../../front/README.md). Este documento se concentra en el backend, sus rutas, configuración, migraciones y pruebas.

## Capas por módulo

- `routes.py` adapta HTTP: recibe DTOs, invoca servicios y declara los DTOs de respuesta.
- `dtos/requests` valida las entradas; `dtos/responses` limita explícitamente los datos que se entregan al frontend. No se serializan entidades ORM directamente.
- `services` contiene los casos de uso y reglas de negocio.
- `repositories` concentra las consultas y el acceso a datos o al lector de archivos.
- `entities` contiene los modelos ORM (`Account`, `AccessToken`, `ExcelImport`, …, todos sobre `core.orm.Base`) y los tipos del dominio (`Role`, `Permission`, `ImportStatus`, `Competency`). Los antiguos módulos de compatibilidad (`models.py`, `role.py`, `permission.py`, `user.py`, `excel/service.py`) se eliminaron; importa siempre desde `entities` o `dtos`.
- Los errores de negocio y de autorización se lanzan como **errores del dominio** (`core.exceptions`: `NotFoundError`, `ConflictError`, `ForbiddenError`, `InvalidDataError`, `AuthenticationError`), sin códigos HTTP. El manejador de `app/__init__.py` decide el código de cada uno y responde `{"detail": ...}`. Los módulos que aún usan `ApplicationError` (con código) pasan a los errores del dominio en la refactorización.
- `migrations/` (raíz del backend) contiene las migraciones Alembic de todos los módulos sobre la metadata de `core.orm.Base`; se aplican con `.	asks.ps1 migrate` (`python -m migrations`).

### Servicios del dashboard (`modules/excel/services`)

| Archivo | Responsabilidad |
|---|---|
| `dashboard_service.py` | Punto de entrada usado por las rutas: compone los servicios y comparte la caché. |
| `dashboard_import_service.py` | Importar, activar, listar y desactivar importaciones. |
| `dashboard_query_service.py` | Overview, programa, estudiante e importación activa (solo lectura). |
| `dashboard_dataset_loader.py` | Arma el `DashboardDataset` desde la base o desde la caché. |
| `dashboard_cache.py` | Caché LRU de datasets por importación. |
| `dashboard_filters.py` / `dashboard_mappers.py` | Filtros y conversión a DTOs de respuesta. |
| `dashboard_audit.py` | Comparación de TD PROGRAMAS con lo calculado desde BD GEN. |
| `dashboard_metrics.py` | Promedios, desviaciones y distribución por niveles. |
| `dashboard_processor.py` / `dashboard_normalizer.py` | Interpretación y normalización de las filas del Excel. |

Las competencias (clave, encabezado en el Excel, columnas en la base y umbrales de nivel) se definen una sola vez en `modules/excel/entities/competency.py`.

## Pasos realizados

1. **Separar la composición de los módulos.** `api` reúne los routers de seguridad y Excel; cada módulo conserva sus propias rutas y lógica. `app` expone `create_app()` y `app` sin incorporar reglas de negocio.
2. **Definir roles y permisos explícitos.** Se modelaron `superadmin`, `instructor` y `estudiante`. Instructor puede consultar/editar perfiles y subir Excel, pero no crear cuentas ni desactivar usuarios; tampoco puede cambiar la contraseña, usuario o rol de otras cuentas. Estudiante solo consulta y edita su propio perfil. Superadmin puede gestionar cuentas y desactivarlas; no se permite desactivar al último superadmin activo.
3. **Añadir autenticación sin registro público.** El login entrega un token opaco aleatorio de 8 horas; solo se guarda su hash en `api_access_tokens`. Las contraseñas se guardan como PBKDF2-HMAC-SHA256 con salt aleatorio, nunca en texto claro. No se agrega una biblioteca de autenticación ni se expone el alta de superadmins.
4. **Aislar las tablas de la API.** `api_users`, `api_access_tokens` y el esquema académico conservan su `DeclarativeBase` propio. Alembic versiona esas tablas sin alterar el `Base` de `core`; el servidor no crea tablas al iniciar.
5. **Incorporar procesamiento Excel protegido.** `POST /excel/read` requiere instructor o superadmin, mantiene los formatos intentados en el código original, valida extensión, limita el archivo a 30 MB y permite elegir la hoja por nombre. Si no se indica, lee la primera. El parseo corre fuera del event loop.
6. **Documentar la operación.** Se añadieron pasos de inicialización, ejecución y rutas para que el frontend consuma la API sin acceso directo a MySQL.

## Permisos y rutas

> Desde la migración `0014_roles_and_faculties` los roles y permisos viven en la base (`roles` — `role_permissions` — `permissions`). Los pasos de arriba describen el esquema inicial (`instructor`, hoy **director de currículo**).

Cada ruta pide un **permiso** (`require_permission`); lo que es solo del superadmin usa `require_superadmin`. El superadmin tiene siempre todos los permisos. Los permisos de cada rol al crear la base:

| Rol | Permisos |
|---|---|
| Superadmin | Todos. Su rol no se desactiva ni se borra. |
| Directivo | Ver resultados, programas, estudiantes, cursos e histórico. Solo lectura. |
| Director de currículo (antes instructor) | Lo mismo que directivo, más gestionar cursos, importar Excel, asignar programas en CORHUILA, ver y editar usuarios (sin cambiar usuario, rol, contraseña ni alcance). |
| Decano | Su perfil. Programas y Estudiantes de sus facultades llegan cuando esas pantallas filtren por alcance. |
| Director de programa | Su perfil. Programas y Estudiantes de sus programas, igual que el decano. |
| Estudiante | Ninguno: es un rol invitado y no inicia sesión. |

- **Alcance:** un decano lleva al menos una facultad (`account_faculties`); un director de programa, al menos un programa (`account_programs`). Las facultades y sus programas (`faculties`, `faculty_programs`) las crea el superadmin; un programa está en una sola facultad.
- **Eliminar es desactivar** (cuentas, roles, permisos y facultades): queda quién y cuándo. Solo el superadmin ve los desactivados, los reactiva o los elimina permanentemente; eso último solo sobre algo ya desactivado y sin uso, y queda en `deletion_log`.
- Roles y permisos **del sistema** no se eliminan permanentemente, y un permiso del sistema no se desactiva: las rutas dependen de sus códigos.

- `POST /auth/login`: recibe `username` y `password`; devuelve `access_token`, `expires_in` y perfil.
- `POST /auth/logout`: revoca el token actual.
- `GET /users/me`, `PATCH /users/me`: perfil propio.
- `GET /users`, `GET /users/{id}`, `PATCH /users/{id}`: consulta/edición según permisos (`read_users`, `update_users`).
- `POST /users`: solo superadmin; cualquier rol activo menos superadmin, con `faculty_ids` (decano) o `program_ids` (director de programa).
- `DELETE /users/{id}`: solo superadmin; desactivación lógica y revocación de sesiones.
- `GET /users/inactive`, `POST /users/{id}/reactivate`, `DELETE /users/{id}/permanent`: solo superadmin.
- `/roles`, `/permissions`, `/faculties`: listar, crear, editar (`PATCH`) y desactivar (`DELETE`) piden `manage_roles` o `manage_faculties`; `/inactive`, `/{id}/reactivate` y `/{id}/permanent` son solo del superadmin.
- `POST /excel/read`: recibe `file` y un `sheet_name` opcional como `multipart/form-data`; si se omite, lee la primera hoja. La respuesta incluye `available_sheets` y `sheet_read`.
- `GET /health`: comprobación de disponibilidad sin consultar la base.

Las rutas protegidas usan `Authorization: Bearer <access_token>`. Se requiere una contraseña de al menos 12 caracteres al crear o cambiar una cuenta. No existe registro público ni endpoint para crear/promover superadmins.

El frontend debe enviar el archivo y el nombre exacto de la hoja en la misma petición. Si envía un nombre que no existe, la API responde `422` con la lista `available_sheets`.

## Configuración y ejecución en Windows

Todas las tareas se ejecutan con [`tasks.ps1`](./tasks.ps1), desde la carpeta del backend. El script usa el Python del `venv` y define `PYTHONPATH` por sí mismo, así que no hace falta activar el entorno ni moverse a `core/`.

| Comando | Qué hace |
|---|---|
| `.\tasks.ps1 install` | Crea el `venv` si no existe e instala `requirements.txt`. |
| `.\tasks.ps1 migrate` | Aplica las migraciones Alembic pendientes. |
| `.\tasks.ps1 bootstrap` | Aplica migraciones y crea el primer superadmin (una sola vez). |
| `.\tasks.ps1 test` | Ejecuta las pruebas automatizadas. |
| `.\tasks.ps1 run` | Arranca Uvicorn con recarga en `http://127.0.0.1:8000` (`-Port` y `-BindHost` son opcionales). |

Si PowerShell bloquea el script por la política de ejecución, permite scripts locales para tu usuario con `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

### 1. Configuración (`core/.env`)

La configuración se lee de `core/.env` (ruta absoluta, no depende de la carpeta desde donde se ejecute). **Este archivo no se versiona.** Créalo a partir de la plantilla:

```powershell
Copy-Item core\.env.example core\.env
```

Debe contener `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` y `DB_NAME`; opcionalmente `LOG_LEVEL` (`INFO` por defecto). La base/schema MySQL debe existir antes y el usuario necesita permisos para crear tablas e índices. Si `DB_USER` o `DB_PASSWORD` están cifrados con Fernet (empiezan por `gAAAAAB`), define `APP_MASTER_KEY` en la terminal antes de ejecutar cualquier tarea; `tasks.ps1` avisa si falta:

```powershell
$env:APP_MASTER_KEY = "<clave-maestra-entregada-por-el-equipo>"
```

No guardes secretos en el repositorio ni los pegues en logs.

### 2. Instalar dependencias

```powershell
Set-Location C:\Users\USUARIO\Desktop\diagnostic-proyect\back\api-reader-excel
.\tasks.ps1 install
```

### 3. Primera ejecución en una base nueva

El bootstrap aplica las migraciones y crea el primer superadmin. Ejecútalo una sola vez:

```powershell
.\tasks.ps1 bootstrap
```

Pide usuario, correo, nombre y contraseña (oculta, mínimo 12 caracteres). Si ya existen las variables `BOOTSTRAP_SUPERADMIN_USERNAME`, `BOOTSTRAP_SUPERADMIN_EMAIL`, `BOOTSTRAP_SUPERADMIN_FULL_NAME` y `BOOTSTRAP_SUPERADMIN_PASSWORD`, las usa sin preguntar. Al terminar, con éxito o con error, borra esas variables de la terminal. Continúa solo si imprime `Cuenta superadmin inicial creada.`; no lo vuelvas a ejecutar cuando ya exista un superadmin.

### 4. Iniciar la API

```powershell
.\tasks.ps1 run
```

Abre `http://127.0.0.1:8000/docs`. Detén el servidor con `Ctrl+C`. Los logs de la aplicación (por ejemplo, los tiempos de lectura de Excel) aparecen en la misma terminal con el nivel de `LOG_LEVEL`.

### 5. Nuevas migraciones

Si se despliega una versión que añade migraciones, aplícalas antes de arrancar:

```powershell
.\tasks.ps1 migrate
```

El comando reconoce una base antigua sin historial Alembic solo si encuentra ambas tablas de seguridad y verifica que coincidan con los modelos. En ese caso marca la revisión inicial de seguridad (`0001`) y aplica las siguientes, incluida la persistencia académica; si el esquema de seguridad está incompleto o distinto, o ya existen tablas académicas sin historial, se detiene sin marcarlas como migradas. El servidor no crea ni migra tablas automáticamente.

## Dashboard histórico de TD PROGRAMAS

La importación histórica mantiene intacto `POST /excel/read` y agrega estas rutas, protegidas con Bearer:

- `POST /excel/dashboard/import`: recibe `file` en los formatos permitidos por el servicio Excel. Abre el libro una vez y procesa únicamente `BD GEN` y `TD PROGRAMAS`.
- `GET /excel/dashboard/active`: devuelve el snapshot activo.
- `GET /excel/dashboard/imports?limit=20`: solo `superadmin`; devuelve importaciones no desactivadas, con el identificador activo.
- `GET /excel/dashboard/admin/imports?limit=100`: solo para `superadmin`; incluye todos los estados y reporta `DELETED` para importaciones desactivadas.
- `DELETE /excel/dashboard/imports/{import_id}`: solo `superadmin`; desactiva lógicamente una importación `ACTIVE`, `HISTORICAL` o `FAILED`, conservando el snapshot y marcando `deleted_at`. Si era activa, se limpia `active_import_id`; las importaciones en proceso o validadas no se pueden desactivar.
- `GET /excel/dashboard/{import_id}`: devuelve filtros, indicadores globales y programas paginados. Quien tiene `view_results` solo consulta el snapshot activo; el `superadmin` puede consultar snapshots históricos disponibles. El tamaño predeterminado y máximo es **50 programas**.
- `GET /excel/dashboard/{import_id}/programs/{program_id}`: devuelve métricas del programa, comparación institucional y filas de resultados. Admite `year`, `simulation`, `group`, `semester`, `test_type`, `presented`, `search`, `page` y `page_size`.
- `GET /excel/dashboard/{import_id}/students/{document}`: devuelve el historial del documento y su comparación con el promedio de programa de cada intento.

El dashboard guarda snapshots normalizados en MySQL y no guarda el archivo binario. El SHA-256 del contenido evita duplicar una importación idéntica. La carga registra `PROCESSING`, inserta resultados y referencia visible de `TD PROGRAMAS` en una transacción y solo activa el snapshot después de validarlo; una carga fallida se registra como `FAILED` sin activar ni dejar resultados parciales. La tabla `excel_dashboard_state` serializa el cambio del snapshot activo. Los snapshots previos se conservan como `HISTORICAL`. La desactivación lógica no elimina filas: los endpoints normales omiten el snapshot y responden `404` ante consultas directas; solo el historial administrativo muestra su estado `DELETED`.

Cada intento de `BD GEN` conserva su fila de origen; las filas no se deduplican por documento o simulacro. Se preservan los niveles fuente Q:U. El promedio `average_global` usa el puntaje GLOBAL de J; los valores no numéricos quedan nulos y no entran en el agregado. El cálculo alternativo por fila desde E:I se conserva separado y nunca sustituye a J: sigue la regla del Excel institucional, con competencias vacías como cero.

Las métricas se calculan sobre registros `APLICA SIMULACRO = Si`. `average_general` promedia conjuntamente todas las notas no nulas de las cinco competencias en esos registros; esta es la medida que el frontend muestra para comparar el resultado general por programa con Power BI. `general_standard_deviation` es muestral y requiere dos o más notas. `average_global` y `global_standard_deviation` conservan la definición previa basada en la columna J; las desviaciones por competencia y del GLOBAL siguen siendo poblacionales. `simple_competence_average` continúa siendo el promedio de los promedios individuales de las competencias, por lo que no equivale a `average_general`. El orden del resumen global usa `average_general`, con valores nulos al final. Las respuestas de historial incluyen ambos promedios del programa (`program_average_global` y `program_average_general`). Los niveles fuente faltantes se presentan como `Sin resultado`.

### Auditoría del libro CORHUILA revisado

En el archivo revisado, `TD PROGRAMAS` es una tabla dinámica cuyo filtro de página usa `AÑO`; la selección guardada es `2026`. Su caché de pivote tiene como origen `BD GEN` y contiene los años 2024, 2025 y 2026. El importador no depende de recalcular esa tabla dinámica: reconstruye los tres años desde `BD GEN` y contrasta los bloques visibles del año guardado. No ejecuta macros ni usa las hojas auxiliares, fórmulas externas o vínculos externos.

La respuesta de importación incluye `source_audit`, con los años de `BD GEN`, el año visible de `TD PROGRAMAS`, las métricas que pueden compararse por programa y simulacro (ambos normalizados) y `data_quality` (ver abajo). Las diferencias se reportan y no se corrigen ni se mezclan automáticamente. Las filas sin documento siguen siendo intentos y cuentan en presentaciones si aplican, pero no se incluyen en estudiantes únicos ni en búsquedas por documento.

### Reglas de datos

- **Programas.** Dos nombres son el mismo programa si coinciden sin tener en cuenta mayúsculas, tildes ni espacios (`academic_programs.normalized_key`, único desde la migración `0004`). Cada escritura encontrada se guarda en `academic_program_aliases`. El nombre visible es el de `TD PROGRAMAS` si existe; si no, la variante con más tildes y, a igualdad, la más frecuente (`services/program_catalog.py`). Cada importación actualiza ese nombre, compartido por todas las importaciones.
- **Semestres.** Un número suelto (`4`) se trata como `SEMESTRE 4` en filtros y comparaciones; `semester_raw` conserva el texto original (`dashboard_normalizer.canonical_semester`).
- **Códigos en puntajes.** Textos no numéricos como `N`, `N/A` o `P` cuentan como "sin puntaje". `source_audit.data_quality` informa por competencia cuántos hay (`score_codes`), cuántas filas tienen un nivel válido sin puntaje numérico (`levels_without_numeric_score`) y qué niveles no son válidos (`unknown_levels`, p. ej. `false`). Las importaciones anteriores a esta versión devuelven `data_quality: null`.

### Pruebas

Desde la carpeta del backend:

```powershell
.\tasks.ps1 test
```

Las pruebas no necesitan `core/.env` ni conexión a MySQL.

## Flujo completo de la API

### Arranque y composición

1. Uvicorn importa `app:app`; `app.create_app()` crea FastAPI y agrega el router central de `api`.
2. `api` ensambla los routers de autenticación, usuarios y Excel. Las reglas de negocio permanecen dentro de sus módulos.
3. Las rutas que requieren base de datos declaran `db: DbSession` (`core/db_session.py`). `get_db` importa `core.database.SessionLocal` de forma diferida y cierra la sesión al terminar la petición; por eso la app y las pruebas se construyen sin `core/.env`.

### Inicio de sesión y autorización

1. `POST /auth/login` valida el JSON con `LoginRequest`.
2. La ruta delega en `AuthService`; `AccountRepository` busca la cuenta por usuario normalizado.
3. `security.py` verifica la contraseña PBKDF2. Si es válida, se genera un token opaco; `TokenRepository` guarda solo su hash y su vencimiento, y el servicio confirma la transacción.
4. `LoginResponse` contiene el token, su duración y un `UserResponse` que no expone el hash de contraseña.
5. En una ruta protegida, `CurrentAccount` extrae el Bearer token, calcula su hash, verifica que exista, no esté revocado y no haya vencido, y carga la cuenta activa. Las dependencias de roles/permisos rechazan operaciones no autorizadas.
6. `POST /auth/logout` marca como revocado el token autenticado.

### Usuarios

1. FastAPI valida el body con el DTO request correspondiente.
2. La ruta invoca `UserService`, que aplica las reglas de rol y alcance (propia cuenta u otras cuentas).
3. `AccountRepository` y `TokenRepository` concentran lecturas y escrituras. Al crear/cambiar contraseña, el servicio almacena el hash, nunca el valor recibido.
4. El servicio confirma cambios y devuelve DTOs response. Las colisiones de usuario/correo se convierten en `409`; al desactivar un usuario también se revocan sus tokens y no se permite desactivar al último superadmin.

### Lectura de Excel

1. `POST /excel/read` autentica la cuenta y comprueba rol y extensión antes de leer el archivo.
2. La ruta lee como máximo 30 MB más un byte para detectar exceso y arma `ReadWorkbookRequest` con archivo y hoja solicitada.
3. `ExcelService` aplica las reglas de tamaño, formato y autorización; mueve el parseo fuera del event loop.
4. `WorkbookRepository` usa fastexcel para cargar la hoja elegida (o la primera si se omite) y produce la entidad `WorkbookRead`.
5. `ReadWorkbookResponse` limita y tipa los datos devueltos al frontend. `POST /excel/read` no persiste; la importación histórica del dashboard sí guarda los resultados y su referencia en tablas académicas versionadas por Alembic.

### Errores

Los servicios expresan errores esperados como errores del dominio (o `ApplicationError` en los módulos que aún no se pasan). El manejador central en `app` los convierte en respuestas HTTP con el status y detalle definidos; errores inesperados no se transforman silenciosamente en éxitos.

## Validación

La validación incluye pruebas unitarias de roles, servicios, DTOs y lectura Excel, además de comparar la migración inicial con el esquema ORM en SQLite. La conexión real a MySQL requiere la llave maestra y credenciales configuradas en el entorno local; no se prueban ni se leen secretos desde este cambio.
