# Estado de entrega y continuidad entre sesiones

> Actualizado el 2 de diciembre de 2026. Permite retomar el desarrollo en otra sesión o equipo sin depender del historial de chat. No contiene credenciales ni valores de `.env`.

## Ramas del repositorio

| Rama | Contenido |
|---|---|
| `dev` | Código: backend en `back/api-reader-excel/` y frontend en `front/`. HEAD: `01fdfdd` (roles 1a: roles y permisos en la base, facultades y eliminación en dos pasos). |
| `docs` | Esta documentación (`docs/`) y la [bitácora de cambios](bitacora/README.md). |
| `main` | Rama principal; aún no recibe los cambios de las fases 1–5. |

Para trabajar en ambas a la vez, usa un *worktree* para `docs` (`git worktree add ../diagnostic-proyect-docs docs`) y así no cambias de rama en la carpeta del código. No copies credenciales, tokens ni el contenido de `core/.env` a Git ni a esta carpeta.

## Plan de mejoras (revisión técnica de noviembre de 2026)

Cada cambio está explicado en orden (qué, dónde y por qué) en la [bitácora](bitacora/README.md).

| Fase | Contenido | Estado | Commit en `dev` |
|---|---|---|---|
| 1 | `.env` fuera de Git, `.env.example`, logging y `tasks.ps1` | Completada | `4c7dd04` |
| 2 | Caché en memoria del dataset del dashboard (~1 s → 5–150 ms por consulta) | Completada | `9ff838b` |
| 3 | Enum de estados, sesión de BD única en `core`, sin módulos de compatibilidad, errores uniformes | Completada | `85ed289` |
| 4 | `DashboardService` dividido, competencias por clave, `Base` y migraciones en `core`, `TD PROGRAMAS` sin encabezado | Completada | `b834696` |
| 5 | Programas unificados (migración `0004`), semestres normalizados, reporte de calidad de datos | Completada | `2ae0476` |
| 6 | Seguridad (limpieza de tokens vencidos, cerrar sesiones al cambiar contraseña, límite de intentos de login), `requirements-dev.txt` con ruff/pytest, CI en GitHub Actions, frontend (URL de API configurable, CSRF en login) | **Pendiente** | — |
| 7 | Escala común de niveles, 4 competencias comparables, nivel calculado | Completada | `d6c5649` |
| 8 | Fuente, periodo y momento; un activo por espacio (migración `0005`) | Completada | `4aa40e7` |
| 9 | Identidad por correo; programa de CORHUILA guardado desde ESE M2 (migración `0006`) | Completada | _(hash)_ |
| 9.1 | Identidad por documento con alias de correo, búsqueda del programa de CORHUILA, Momento 4 (migración `0007`) | Completada | `d20ecc5` |
| 10 | Importación de CORHUILA (estudiante y programa guardados), lista por revisar, periodo obligatorio, `tasks.ps1 backup` | Completada | `58ecc73` |
| 11 | Dashboard comparativo del último periodo, cruce por nombre con histórico de ESE, programa manual (migración `0008`) | Completada | `55c48af` |
| 12a | `dashboard.js` dividido en módulos ES, sin cambio visible | Completada | `b52c39d` |
| 12b | Dashboard con ESE y CORHUILA lado a lado, filtros en cascada desde el último periodo, módulos ESE y CORHUILA ("Sin programa" con asignación manual), carga solo del periodo actual y el anterior | Completada | `f098f42` |
| 13a | Estudiantes de los Excel por nivel (N1–N4 y Sin resultado) con filtro de periodo, ESE con Año → Periodo → Momento, "Ver módulo" con los filtros del dashboard | Completada | `73f7949` |
| 12c | Crecimiento por programa (M1 → M2 → CORHUILA → M3); necesita un endpoint nuevo | **Pendiente** | — |
| 13b | Cursos por nivel y materia (nombre, descripción, metodología), inscripción en bloque por el nivel en la materia, eliminación lógica con auditoría y restauración solo del superadmin (cursos e importaciones); migraciones `0009`–`0011` | Completada | `85516ad` |
| Operación | Copia diaria solo con cambios, tarea programada de Windows (02:30) y `tasks.ps1 reset` para empezar desde cero | Completada | `08804a2` |
| Interfaz | Menú lateral con scroll (siempre se ve "Cerrar sesión") y ventana de confirmación propia en lugar de las alertas del navegador | Completada | `aad5b3c` |
| 14 | Matriculados (solo superadmin): carga por periodo con todas las columnas y listado con filtros; fuente principal de CORHUILA (programa, documento y semestre por documento, o por nombre completo y uno de los dos correos); doble programa en los dos programas; migraciones `0012`–`0013` | Completada | `6ae0a75` |
| 15 | Módulo CORHUILA con filtros de programa y semestre, búsqueda por nombre, documento, correo o programa, detalle por programa (indicadores, gráfica y estudiantes) y tabla de estudiantes | Completada | `0ffbdbc` |
| 16 | ESE y CORHUILA con los mismos tres componentes (filtros, resumen con gráfica por competencia y tarjetas de programas); en CORHUILA, Momento fijo y semestre y búsqueda en la tabla de estudiantes; sin "Todas las asignaturas" ni selector de programa en ESE | Completada | `ea1f477` |
| Roles 1a | Roles y permisos en la base (`roles` — `role_permissions` — `permissions`), cinco roles (superadmin, directivo, director de currículo = antes instructor, decano, director de programa) y estudiante como invitado; facultades con programas y alcance de cada cuenta; eliminar en dos pasos con reactivar y eliminar para siempre solo del superadmin; errores del dominio sin HTTP; migración `0014` | Completada (migración aplicada en MySQL local) | `01fdfdd` |
| Roles 1b | Menú por módulos desplegables (Manejo estudiantil, Histórico, Seguridad); pantallas de Seguridad (Usuarios con editar, Crear cuenta con alcance, Roles, Permisos y Facultades), cada una con desactivados (reactivar o eliminar para siempre escribiendo el nombre); proxy `admin.php` | Completada (probada en el navegador) | `7ba6a08` |
| Roles 2 | Menú armado con los permisos del rol; directivo de solo lectura (sin botones de crear, subir, asignar ni eliminar); Histórico de solo consulta para directivo y director de currículo; pantalla **Programas** (ESE y CORHUILA por programa), inicio del decano y del director de programa con solo sus programas; `GET /users/me` con permisos; migración `0015` | Completada (probada en el navegador con cada rol) | `3981df9` |
| Roles 3a | Trazabilidad → **Progreso por programa**: M1 → M2 → CORHUILA → M3 en un periodo, con promedio del archivo, promedio estricto (los que debían presentar y no lo hicieron cuentan 0) y "presentaron X de Y"; detalle de cada programa periodo a periodo con gráfica. Debían presentar: M1 = semestre 1, M2 = semestre 4, CORHUILA = semestres 5 y 6, M3 = semestre 7, según el archivo de matriculados del mismo periodo | Completada (probada en el navegador) | `c5ead2b` |
| Roles 3b | Trazabilidad → **Por estudiante**: buscar por nombre, documento o correo, o por programa; semestre actual (matriculados), siguiente prueba, etapas M1 → M2 → CORHUILA → M3 (presentada, no presentó, sin registro, le toca ahora, más adelante) y cada evaluación con su momento, semestre, promedio, nivel y las 4 competencias; enlaces desde Estudiantes y desde el detalle de un programa | Completada (probada en el navegador) | `781b8be` |
| Roles 4 | Estudiantes para el decano y el director de programa, limitado en la API a sus programas (conteos, filtro de programa y totales); pantalla de inicio: Dashboard, si no Progreso por programa, si no la primera del menú; migración `0016` | Completada (migración aplicada en MySQL local; probada en el navegador) | `7a887f0` |
| Ajustes de trazabilidad | "A la espera" solo en los periodos que todavía se pueden cargar (el actual y el anterior, los mismos de Importar Excel); en los anteriores, "Sin datos" (Progreso por programa y Dashboard); **Por estudiante** como tabla de todos los estudiantes, de 25 en 25 con flechas ‹ › a los lados, con su semestre actual y M1 → M2 → CORHUILA → M3, primero los de pruebas más recientes, filtros de búsqueda, programa, año y periodo | Completada (probada en el navegador) | `bb03f93` |
| Arreglos 045 | Dashboard: el programa más bajo de ESE y el de CORHUILA, lado a lado, y la competencia más baja en común con las mismas dos columnas, todo centrado. Contraseña: nadie cambia la suya desde la aplicación; se pide un **código de 6 dígitos** al correo registrado (Mi perfil o "¿Olvidaste tu contraseña?" del login) y con él se pone la nueva; el superadmin cambia la de otra cuenta solo con el código que le llega a esa persona y ella le dicta; migración `0017`; correo por SMTP (Mailpit en desarrollo) | Completada (migración aplicada en MySQL local; probada en el navegador y con Mailpit) | `e013394`, `fdb6610`, `8215a77`, `3958a49` y `1294c42` |
| Arreglos 046 | Estudiantes pasa solo a un nivel con registros al cambiar de año o de periodo (o avisa que el periodo no tiene); los recuadros de ESE, CORHUILA y el Dashboard muestran **Presentaron** (de N habilitados) y **Faltaron por presentar**; Progreso por programa explica que el «Estricto» es una métrica del sistema; en Sin resultado se dice qué prueba no presentó (ESE M1…M3 o CORHUILA) y en qué periodo | Completada (probada en el navegador) | `675703b`, `c024d65`, `1ed2f6d` y `97c6dcf` |
| Roles 5a | Módulo **Sistema** del superadmin (`view_system`): **Consumo de servicios** (peticiones, tiempo medio, p95, errores y datos por servicio, por hora o por día, rutas más lentas, peticiones por rol y "Necesita apoyo" si el p95 pasa de 2 s o los errores 5xx del 5 %) y **Estado del sistema** (API, servidor, MySQL, caché, correo y avisos, cada 30 s). La API mide cada petición y la guarda por hora en `service_metrics` (90 días); migración `0018`; `psutil`. **Al actualizar otro equipo:** `.\tasks.ps1 install` (sin `psutil` la API no arranca) y `.\tasks.ps1 migrate` | Completada (migración aplicada en MySQL local; probada en el navegador) | `fb2d255` |
| Roles 5b | **Sistema → Auditoría** del superadmin (`view_audit`): quién hizo qué, cuándo, desde qué IP y navegador y qué cambió (antes y después). Registra inicios de sesión (también los fallidos, con el motivo), códigos y cambios de contraseña, y todo lo que cambia datos: cuentas, roles, permisos, facultades, importaciones, matriculados y cursos. Filtros por fechas, persona, módulo, acción, texto y "solo fallidas"; avisa (sin bloquear) 5 o más intentos fallidos de un usuario o IP en 15 minutos. Tabla `audit_log` (2 años), migración `0019`; PHP reenvía la IP real (`TRUSTED_PROXIES`); `logout.php` revoca el token en la API. **Al actualizar otro equipo:** `.\tasks.ps1 migrate` (sin `0019` nadie puede iniciar sesión) | Completada (migración aplicada en MySQL local; probada en el navegador) | `1d72f5c` |
| Participación | Pedido del director: **Participación** (debajo de Dashboard; superadmin, directivo y director de currículo, permiso `view_participation`). Por programa: debían presentar (matriculados), presentaron, faltan y %, en todas las pruebas o en M1, M2, CORHUILA o M3, solo en periodos con matriculados; gráfica de barras con Cumple (≥ 80 %), En riesgo (≥ 60 %) y Crítico, y tabla con el total institucional. Clic en un programa → su Progreso por programa → sus estudiantes. Migración `0020` (solo el permiso). **Al actualizar otro equipo:** `.\tasks.ps1 migrate` | Completada (migración aplicada en MySQL local; probada en el navegador) | `dcf7420` |
| Participación con alcance | Participación también para el **decano** (programas de sus facultades) y el **director de programa** (sus programas), con "Total de tus programas"; es su pantalla de inicio. Migración `0021`. **Al actualizar otro equipo:** `.	asks.ps1 migrate` | Completada (migración aplicada en MySQL local; probada en el navegador) | `2820732` |
| Faltantes y filtros | **Participación:** "Faltan" separado en ESE y CORHUILA, botón ESE, y la lista **Estudiantes que no presentaron** (de matriculados, por prueba, programa y búsqueda). **Por estudiante:** filtros por **prueba** y **estado** (presentó, no presentó o todavía no). Sin migración | Completada (probada en el navegador) | `2820732` |
| Aviso "Sin pruebas en el sistema" | En la lista de quienes no presentaron, la etiqueta "Sin pruebas en el sistema" para quien está en matriculados pero en ningún archivo; en Por estudiante, sin resultados sale un aviso centrado que explica por qué, con "Buscarlo en Participación" (lleva la búsqueda) y "Ver todos" (bitácora 051, ajuste) | Completada (probada en el navegador) | `b3a3fe7` |
| Arreglo 052 | Los estilos y el JavaScript se piden con la fecha del archivo (`?v=`), también los módulos importados (mapa de importación): el navegador toma siempre la versión nueva, sin Ctrl + F5 | Completada (probada en el navegador) | `8dfba1e` |
| 14c | Crear cuentas de estudiantes a partir de matriculados; más roles que puedan subir matriculados | **Pendiente** — más adelante | — |
| 13c | Exportar los estudiantes (por curso o por nivel) a Excel, o una carga masiva, para crearlos en la plataforma oficial de CORHUILA | **Pendiente** — por definir con el usuario | — |
Decisiones de negocio tomadas para los roles (02/12/2026):

- Cinco roles: **superadmin** (todo), **directivo** (solo lectura de todo menos administración), **director de currículo** (el instructor con otro nombre), **decano** (solo lectura de Programas y Estudiantes de sus facultades) y **director de programa** (lo mismo, de sus programas; puede tener varios). **Estudiante** queda como invitado sin inicio de sesión.
- Roles y permisos en tablas (`roles` — `role_permissions` — `permissions`). La migración crea los del sistema y el superadmin crea, edita, desactiva o elimina cualquier registro desde la interfaz.
- Las facultades no vienen en los datos: el superadmin las crea, les asigna programas y vincula a cada decano o director con sus facultades o programas.
- Eliminar en dos pasos en todo: desactivar primero; en una sección solo del superadmin, reactivar o eliminar para siempre, con confirmación en el frontend.
- Solo el superadmin crea cuentas, con respaldo y autorización; queda en los términos de uso.
- Histórico: el superadmin ve y restaura todo; los demás roles ven qué Excel se subieron y cuál está activo, sin cambiar nada.

Decisiones de negocio tomadas en la fase 14 (27/11/2026):

- El archivo de **matriculados** de cada periodo es la fuente principal de CORHUILA. Se guardan todas sus columnas, pero solo se muestran en el módulo del administrador.
- Solo el **superadmin** sube matriculados, para evitar que los docentes suban archivos distintos.
- **Doble programa:** el mismo resultado cuenta en los dos programas. En las listas individuales el estudiante aparece una vez por programa.
- El semestre de matriculados es el semestre actual del estudiante y completa el que CORHUILA no trae.
- Sedes y modalidades (`-PITALITO`, Virtual, Híbrida) se toman como vienen.
- Si una fila de CORHUILA no cumple nombre y correo a la vez, sigue la regla de ESE y, si tampoco, queda por revisar.

Decisiones de negocio tomadas en la fase 5 (22/11/2026):

- Unificar programas que solo difieren en tildes, mayúsculas o espacios.
- Tratar `4` como `SEMESTRE 4`.
- Mantener la regla del GLOBAL del Excel (competencias vacías = 0).
- Los códigos `N` y `P` de "Comunicación escrita" tienen significado desconocido: siguen como sin puntaje y se reportan en `source_audit.data_quality` para que alguien los aclare.

## Tareas operativas pendientes

1. **Aplicar las migraciones en cada MySQL** (con copia de seguridad: `0004` fusiona programas y no se revierte):

   ```powershell
   $env:APP_MASTER_KEY = "<clave>"
   .\tasks.ps1 migrate
   ```

2. **Credenciales:** `core/.env` estuvo versionado hasta el commit `764a5b6` y sigue en el historial de Git. `DB_USER` y `DB_PASSWORD` van cifrados, pero `DB_HOST`, `DB_PORT` y `DB_NAME` están en texto plano. Si el repositorio es o será público, conviene rotar las credenciales de MySQL.
3. Aclarar con la institución qué significan los códigos `N` y `P`.

## Qué está construido

### Backend

- API FastAPI (monolito modular): `modules/security` (autenticación con token opaco, usuarios, roles) y `modules/excel` (lectura de Excel y dashboard académico).
- `POST /excel/read` lee una hoja sin persistir; `POST /excel/dashboard/import` guarda snapshots de `BD GEN` y la referencia visible de `TD PROGRAMAS` en MySQL (no guarda el archivo).
- Dashboard: vista global, programa y estudiante con filtros; auditoría frente a `TD PROGRAMAS` y reporte de calidad de datos; caché en memoria por importación.
- Operación con `tasks.ps1` (install, migrate, bootstrap, run, test) y logging configurable.
- 58 pruebas automatizadas en SQLite.

### Frontend

- PHP con sesión del lado del servidor y llamadas autenticadas a la API; no requiere Node.js.
- Pantallas por rol: dashboard, usuarios, estudiantes, reporte, perfil e importaciones (superadmin).
- El dashboard usa el proxy `front/partials/dashboard/data.php` y dibuja gráficos SVG.
- Ajuste de usabilidad del dashboard: tarjetas de seis programas por página, selector limitado por filtros activos y búsqueda de estudiantes sin recargar la vista.

Guías: [Instalación y uso](03-instalacion-y-operacion.md), [API](04-api.md), [Flujo del dashboard](09-flujo-dashboard-academico.md), [Frontend](08-frontend.md).

## Validación registrada (22/11/2026)

- `.\tasks.ps1 test`: 58 pruebas OK.
- `pyflakes` sobre `modules`, `core`, `app`, `api`, `tests`, `migrations` y `scripts`: sin avisos.
- Libro real `CORHUILA.xlsm` (3.819 filas): las fases 3 y 4 no cambiaron ningún resultado (comparación completa de respuestas y filas guardadas). La fase 5 solo cambió lo decidido: 27 → 17 programas y 9 → 7 semestres; KPIs, historiales y auditoría (14 diferencias) iguales.
- Uvicorn real: `/health` responde y las rutas protegidas sin token devuelven `401` con `WWW-Authenticate: Bearer`.

Las pruebas de migraciones se ejecutan sobre SQLite; no demuestran que ya se aplicaron en el MySQL de cada equipo.

## Mejora del dashboard frontend (23/11/2026)

- Se reemplazó el gráfico comparativo lateral por una cuadrícula amplia de tarjetas; cada tarjeta abre el detalle del programa.
- Se distribuyen seis programas por página: 17 programas generan 3 páginas y 12 programas del año 2024 generan 2. Los botones tienen límites y no repiten páginas.
- El selector de programa usa la lista ya filtrada por año y simulacro, no el catálogo global.
- La búsqueda del programa refresca solo la tabla de estudiantes mediante fetch y mantiene el foco sin desplazar intencionalmente la página al inicio.
- Se corrigió la ruta de carga del nivel estudiante para solicitar su historial, en vez de llamarse recursivamente.
- El proxy de overview pide hasta 50 programas en una sola respuesta, suficiente para el catálogo actual. Si en el futuro se exceden 50 programas, habrá que ampliar la paginación de overview manteniendo opciones de filtro completas.

## Comparación de promedio general con Power BI (23/11/2026)

- Se agregó `average_general`, promedio conjunto de las notas no nulas de las cinco competencias de intentos presentados. `average_global` (columna J) y `simple_competence_average` conservan sus significados.
- La desviación `general_standard_deviation` es muestral; las desviaciones anteriores permanecen poblacionales.
- El overview ordena por promedio general; el historial estudiantil entrega `program_average_general`. Las tarjetas y los KPI del frontend usan **Promedio general**, conservan hasta dos decimales y mantienen compatibilidad con una API anterior sin el nuevo campo.
- La verificación autenticada contra el snapshot local de `CORHUILA.xlsm`, con `SIMULACRO 2026-2 MOMENTO 1`, reprodujo a dos decimales los 14 promedios reportados por Power BI. Sistemas `149,43`, Negocios Internacionales `142,03`, Industrial `140,61`, Financiera y Bursátil `140,44` y Administración Comercial `138,85`; el promedio GLOBAL existente se mantuvo en `144`, `136,57`, `123,8`, `137,82` y `126`, respectivamente.
- `.\venv\Scripts\python.exe -m unittest discover -s tests`: 61 pruebas OK, incluidas las nuevas comprobaciones de promedio, desviación muestral, nulos y orden. `.\tasks.ps1 test` no pudo iniciarse porque la política de ejecución de PowerShell bloquea scripts en el entorno; se ejecutó el mismo `unittest` desde el venv.

La bitácora técnica está en [mejora de interacción del dashboard](bitacora/021-dashboard-frontend-interacciones.md). Para ejecutar validaciones, sigue [Pruebas y desarrollo](07-pruebas-y-desarrollo.md).

## Archivos de referencia en el código (rama `dev`)

| Archivo | Responsabilidad |
|---|---|
| `back/api-reader-excel/tasks.ps1` | Tareas de instalación, migración, arranque y pruebas. |
| `back/api-reader-excel/core/` | Configuración, sesión por petición, `Base` ORM, errores y logging. |
| `back/api-reader-excel/migrations/` | Alembic: `runner.py` y revisiones `0001`–`0004`. |
| `back/api-reader-excel/modules/excel/routes.py` | Endpoints del dashboard y controles de acceso. |
| `back/api-reader-excel/modules/excel/services/` | Importación, consultas, caché, auditoría, reglas de programas y calidad de datos. |
| `back/api-reader-excel/modules/excel/entities/` | Modelos ORM y dominio (`ImportStatus`, `Competency`, dataset). |
| `back/api-reader-excel/scripts/bench_dashboard.py` | Medición de rendimiento. |
| `front/index.php`, `front/partials/` | Navegación por rol y pantallas. |

## Al retomar

1. `git fetch` y revisa `git status` en `dev` y en el worktree de `docs`.
2. Lee la [bitácora](bitacora/README.md) para entender los cambios recientes.
3. Sigue [Instalación y uso](03-instalacion-y-operacion.md) y aplica las migraciones pendientes.
4. **Respaldo diario:** en cada equipo donde corra la base, programa la copia con `.\tasks.ps1 schedule-backup -At 02:30` (requiere `APP_MASTER_KEY` en las variables de entorno del usuario). En el equipo de desarrollo ya está programada desde el 26/11/2026.
