# Frontend PHP

> Actualizado el 3 de diciembre de 2026 (rama `dev`, arreglos 045).

## Propósito

Interfaz web para que el director de currículo (antes instructor) y el superadmin carguen los Excel de ESE y CORHUILA, comparen resultados, revisen a los estudiantes por nivel y armen cursos por nivel y materia. El superadmin sube además el archivo de matriculados de cada periodo.

- Está hecha en **PHP**, que pinta cada pantalla en el servidor, y en **JavaScript con módulos ES nativos** (`type="module"`), que pide los datos a la API.
- **No necesita** Node.js, npm ni compilación.

## Estructura

| Ruta | Responsabilidad |
|---|---|
| `front/index.php` | Verifica la sesión, consulta el perfil, arma el menú por módulos según el rol, valida la vista pedida (`?view=`) y carga su pantalla, su CSS y su JS. Procesa los formularios de perfil, carga de Excel e importaciones. Define `periodosDeCarga()` y `vistasDelMenu()`. |
| `front/api_client.php` | Sesión PHP (8 horas, cookie `HttpOnly` y `SameSite=Lax`), token Bearer y llamadas cURL (JSON y multipart). Define `API_BASE_URL`. `cabecerasDeOrigen()` envía en cada llamada la IP y el navegador de quien usa el front (`X-Client-IP`, `X-Client-Agent`) para la auditoría. |
| `front/login.php`, `front/logout.php` | Inicio y cierre de sesión. El login enlaza "¿Olvidaste tu contraseña?" y muestra el aviso después de cambiarla. `logout.php` llama primero a `POST /auth/logout`: el token deja de servir en la API y la auditoría anota "Cerró sesión". |
| `front/recuperar.php` | **Cambiar contraseña con código**, sin sesión: correo → código (6 dígitos, se confirma con la API) → contraseña nueva y su confirmación. El estado va en la sesión del servidor; al terminar la limpia (la API cerró las sesiones) y vuelve al login. "Enviar otro código" y "Usar otro correo". |
| `front/dashboard.css` | Estilos globales: colores, barra lateral con scroll y módulos desplegables, botones, tablas, ventana de confirmación y versión móvil. |
| `front/dashboard.js` | Menú móvil (abrir un módulo no lo cierra; elegir una pantalla sí), la ventana de confirmación `window.appConfirm` y los formularios con `data-confirm`. |
| `front/partials/shared/` | Lo que comparten varias pantallas (tabla siguiente). |
| `front/partials/<módulo>/` | `screen.php` (plantilla), `style.css` y, si la pantalla consulta datos, `js/main.js`. |

Contenido de `front/partials/shared/`:

| Archivo | Para qué |
|---|---|
| `data.php` | **Proxy** de mismo origen hacia la API: valida los parámetros, adjunta el token y pide el token CSRF en los cambios (POST). `DASHBOARD_PERMISSIONS` dice qué permiso pide cada consulta (basta con uno; `superadmin` es solo para él). |
| `js/permissions.js` | `can(permiso)`: lee los permisos de `<body data-permissions>` para mostrar u ocultar botones. |
| `admin.php` | **Proxy de Seguridad**, solo para el superadmin. Consultas `GET ?resource=users\|users_inactive\|roles\|roles_inactive\|permissions\|permissions_inactive\|faculties\|faculties_inactive\|programs`. Cambios `POST ?resource=change` con `{entity, action, id, data}`: `entity` es `users`, `roles`, `permissions` o `faculties`; `action` es `create`, `update`, `deactivate`, `reactivate` o `delete` (eliminar para siempre). Solo deja pasar los campos que la API acepta en cada entidad y pide el token CSRF. |
| `admin.css` | Estilos de las pantallas de Seguridad: pestañas, etiquetas, ventanas con formulario y listas de casillas. |
| `js/admin.js` | `adminList` y `adminChange` (llamadas a `admin.php`), `openFormDialog` (ventana con formulario que muestra el error sin cerrarse), `confirmPermanentDelete`, `setupTabs`, `checklist` (casillas con buscador sin importar tildes) y ayudas de pantalla. |
| `js/account-scope.js` | Rol y alcance de una cuenta: facultades para el decano y programas para el director de programa. Lo usan Crear cuenta y Editar usuario. |
| `js/permission-groups.js` | Grupos de permisos (Consulta, Cursos, Archivos y datos, Usuarios, Administración, Perfil y Permisos propios). |
| `style.css` | Tarjetas y gráficas. |
| `filters-panel.php` y `js/filters-panel.js` | **Componente de filtros** de ESE y CORHUILA: Año → Periodo → Momento y Asignatura, "Restablecer" y el resumen de lo elegido. |
| `results-summary.php` y `js/results-summary.js` | **Componente de resumen** de ESE y CORHUILA: 4 indicadores (promedio general, nivel promedio, **Presentaron** "de N habilitados" y **Faltaron por presentar**, resaltado con `.kpi-card-missing`) y la gráfica "Promedio por competencia"; la asignatura elegida queda resaltada. |
| `program-cards.php` y `js/program-cards.js` | **Componente de programas** de ESE y CORHUILA: tarjetas de 6 en 6 con el promedio general o el de la asignatura; al pulsarla se abre el detalle. |
| `compare-side.php` y `js/compare-side.js` | Plantilla de una mitad del comparativo del Dashboard, con los mismos 4 indicadores. |
| `js/participation.js` | `participation(metrics)`: presentaron (`presentations`), faltaron (`not_presented_records`) y habilitados (la suma), con sus porcentajes. Lo usan el resumen y cada mitad del Dashboard. |
| `js/api.js` | `apiRequest` (consultas) y `apiPost` (cambios con CSRF). |
| `js/dom.js` y `js/format.js` | Ayudas de pantalla y de formato de números. |
| `js/periods.js` | Año y periodo del año para los filtros. |
| `js/confirm.js` | `confirmAction`, la confirmación que usan los módulos ES. |
| `js/charts/` | Gráficas SVG. |

## Módulos de pantalla

| Vista (`?view=`) | Carpeta | Función |
|---|---|---|
| `enrollment` | `enrollment/` | **Solo superadmin; primera opción de su menú.** Carga del archivo de matriculados por periodo (el actual o el anterior), tarjetas con las cargas y la lista completa con filtros (periodo, programa, semestre, tipo de documento, género y estrato) y búsqueda. |
| `participation` | `participation/` | **Participación** (`view_participation`), debajo de Dashboard. Periodo (solo los que tienen matriculados; fijo si hay uno, lista si hay varios; sin ninguno, "Falta el archivo de matriculados") y botones Todas / ESE M1 / ESE M2 / CORHUILA / ESE M3 (`&test=`; una prueba sin archivo sale deshabilitada con "A la espera" o "Sin datos"); cuatro recuadros (debían presentar, presentaron, faltan y participación institucional); gráfica de barras por programa, de mayor a menor %, con color de estado (Cumple ≥ 80 %, En riesgo ≥ 60 %, Crítico) y la línea de la meta; tabla con debían, presentaron, faltan, %, estado, el % de cada prueba y el total institucional. Botón **ESE** (los tres momentos); con "Todas", *Faltan* se separa en ESE y CORHUILA (en el recuadro, como texto; en la tabla, etiquetas `ESE n` y `CORH n` sin las que van en 0, en la misma línea del número, que baja a la lista con ese programa). Sección **Estudiantes que no presentaron** (`participation_missing`): la prueba elegida arriba, programa (`&missing_program=`) y búsqueda, tabla de 25 en 25 con quién, documento, programa, semestre y qué le falta; el nombre abre `student_trace&search=DOCUMENTO` si está en algún archivo; si no, lleva la etiqueta "Sin pruebas en el sistema" (con su explicación en el `title`). Cada barra y cada nombre de programa abre `programs&program=ID`. Con alcance (`scoped`), "Participación de tus programas" y "Total de tus programas"; sin programas asignados, lo avisa. Inicio del decano y del director de programa. Usa `participation`. |
| `programs` | `programs/` | **Trazabilidad → Progreso por programa** (`view_programs`). Vista general: un periodo, una fila por programa y una columna por etapa (M1 · semestre 1, M2 · 4, CORHUILA · 5 y 6, M3 · 7), cada celda con el promedio, el **estricto** y "presentaron X de Y" (si la prueba no tiene archivo: "A la espera" en los periodos que todavía se pueden cargar —`data-waiting-periods`, de `periodosDeCarga()`— y "Sin datos" en los anteriores; "Sin resultados" si el programa no aparece). Filtros Año → Periodo y búsqueda por nombre. Pulsar un programa abre su **detalle** (`&program=ID`, con `pushState`): gráfica de líneas por etapa (`js/chart.js`) y tabla periodo a periodo. Usa `progress` y `progress_history`. En la vista general y en el detalle, el recuadro `.programs-strict-note` explica que el «Estricto» es una métrica del sistema (cuenta con 0 a quienes debían presentar y no lo hicieron, para incentivar que presenten). **Inicio del decano y del director de programa**, que solo ven los suyos. Sin archivos, avisa que se espera al director de currículo; sin programas asignados, pide hablar con el administrador. |
| `dashboard` | `dashboard/` | **Inicio.** ESE y CORHUILA lado a lado en un periodo. Filtros en cascada Año → Periodo → Momento (solo ESE) → Programa, que arrancan en el último periodo. Abajo, el **programa más bajo de ESE y el de CORHUILA, lado a lado** (si una prueba no tiene archivo, lo dice) y la competencia más baja en común. "Ver módulo" abre ESE o CORHUILA con los mismos filtros. Una prueba sin archivo dice "A la espera del archivo" en los periodos que todavía se pueden cargar y "Sin datos en este periodo" en los anteriores. |
| `ese` | `ese/` | **Histórico de ESE.** Los tres componentes compartidos: filtros (Año → Periodo o "Todo el año" → Momento y Asignatura), resumen con la gráfica por competencia, y TD PROGRAMAS con las tarjetas de programas. Vista de programa y vista de estudiante. |
| `corhuila` | `corhuila/` | Resultados de CORHUILA por periodo, con los mismos tres componentes que ESE: filtros (solo periodos con archivo; Momento fijo en "Momento único"), resumen con la gráfica y tarjetas de programas. Pulsar una tarjeta abre el detalle del programa. Tabla de estudiantes de 25 en 25 con semestre y búsqueda en su cabecera, y lista **"Sin programa"** con asignación manual y "Recalcular cruce" (sin `manage_corhuila_programs`, la lista es de consulta y dice "Por asignar"). |
| `report` | `report/` | **Importar Excel:** prueba (ESE o CORHUILA), periodo (solo el actual o el anterior) y archivo. |
| `students` | `students/` | **Estudiantes de los Excel** en 5 grupos: N1–N4 y Sin resultado. Filtro Año → Periodo (o "Todo el histórico"), búsqueda y programa. Elegir un nivel no cambia el periodo. Al cambiar de año o de periodo (`followData`), si el nivel elegido queda en 0 y otro tiene registros, pasa al primero con registros; si el periodo no tiene a nadie, lo dice. En Sin resultado, la columna "Según" dice qué prueba no presentó y en qué periodo (`missed_tests` y `missed_period`), en naranja. El documento se muestra con su tipo (`C 1075…`) y quien tiene doble programa aparece una vez por programa. Con `view_programs`, el nombre lleva a **Por estudiante**. |
| `courses` | `courses/` | **Cursos:** Nivel → Curso (materia, nombre, descripción y metodología) → Estudiantes. "Agregar estudiantes" inscribe en bloque por el nivel en la materia; también "Ver estudiantes" (con "Quitar") y "Eliminar" (lógico). Sin `manage_courses` (directivo) solo se ven los cursos y sus estudiantes. |
| `courses_deleted` | `courses_deleted/` | **Solo superadmin.** Tabla de cursos eliminados con toda su información y el botón "Habilitar". |
| `imports` | `imports/` | **Histórico de Excel**, con la prueba y el periodo de cada archivo. El superadmin (`manage_imports`) ve también las desactivadas, con su auditoría, y puede desactivar y restaurar. Con `view_history` (directivo, director de currículo) es de consulta: las vigentes y cuál está activa. |
| `users` | `users/` | **Solo superadmin (Seguridad).** Pestañas Activas y Desactivadas, con búsqueda y filtro por rol. Activas: Editar (nombre, correo, usuario, rol, alcance y contraseña nueva opcional) y Desactivar. Desactivadas: Reactivar y Eliminar para siempre. |
| `create_user` | `create_user/` | **Solo superadmin (Seguridad).** Crear cuentas de cualquier rol activo que inicie sesión, menos superadmin. Según el rol aparecen las facultades (decano) o los programas con buscador (director de programa). |
| `roles` | `roles/` | **Solo superadmin (Seguridad).** Roles con su código, si inician sesión, cuántos permisos y cuántas cuentas. Crear o editar (nombre, descripción, "Puede iniciar sesión" y casillas de permisos por grupo) y Desactivar; en Desactivados, Reactivar y Eliminar para siempre (bloqueado en los del sistema y en los que tienen cuentas). |
| `permissions` | `permissions/` | **Solo superadmin (Seguridad).** Permisos con su código, grupo y los roles que los tienen. Crear y renombrar; los propios se desactivan y, si ningún rol los tiene, se eliminan para siempre. |
| `faculties` | `faculties/` | **Solo superadmin (Seguridad).** Facultades con sus programas y decanos. Crear o editar con la lista de programas; un programa que ya es de otra facultad aparece bloqueado con su nombre. En Desactivadas, Reactivar y Eliminar para siempre (bloqueado si tiene decanos). |
| `student_trace` | `student_trace/` | **Trazabilidad → Por estudiante** (`view_programs`). **Lista** como la de Progreso por programa: una fila por estudiante (nombre y documento, programa, semestre actual) y una columna por etapa (promedio y periodo si la presentó; si no, su estado), de 25 en 25 con **flechas ‹ › a los lados** que acompañan al desplazarse (`position: sticky`). Primero los de pruebas más recientes. Filtros: búsqueda por nombre, documento o correo (3 letras o más, con espera de 300 ms), programa (`&program=ID`, también desde el detalle de Progreso por programa), **año y periodo** (los que tienen alguna prueba en él), **prueba y estado** (`&stage=`, `&status=`: presentó, no presentó o todavía no; la prueba sola no filtra y avisa; con "No presentó" una nota remite a Participación para los que nunca presentaron; sin resultados, la tabla se esconde y sale un aviso centrado (icono, título con lo buscado y, si se buscó a alguien, "¿Por qué puede pasar?" con el botón "Buscarlo en Participación", que abre `participation&missing_search=TEXTO` con la búsqueda escrita y la página bajada a la lista, y "Ver todos")); "Ver todos" los quita. Filtros, página, año y periodo van en la URL. Detalle (`&student=ID`, con `pushState`): documento, programa, semestre actual (matriculados), siguiente prueba, tarjetas de las 4 etapas con su estado, gráfica de su promedio en cada prueba (`charts/trend.js`) y tabla de evaluaciones con momento, semestre (marca "matriculados" si no lo trae la prueba), promedio, nivel y las 4 competencias. Usa `trace_search` y `trace_student`. |
| `system_usage` | `system/usage.php` | **Sistema → Consumo de servicios** (`view_system`, hoy solo superadmin). Rango en la URL (`&range=24h`, `7d`, `30d` o `90d`) y Actualizar. Recuadros (peticiones y datos enviados, tiempo medio, porcentaje de errores 5xx en naranja si pasa del umbral, servicio más lento), barras de peticiones por hora o por día con los 5xx en rojo (`js/usage.js`), tabla por servicio con "Necesita apoyo" y su motivo, las 10 rutas más lentas y las peticiones por rol. Usa `system_usage`. |
| `system_status` | `system/status.php` | **Sistema → Estado del sistema** (`view_system`). Avisos o "Todo en orden"; recuadros de procesador, memoria, disco y tiempo de respuesta de la base; detalle de la API, MySQL, la caché del dashboard, el correo, las 10 tablas más grandes y el registro de consumo. Se actualiza cada 30 s mientras la pestaña está a la vista (`js/status.js`). Usa `system_status`. Formatos compartidos en `system/js/format.js`. |
| `system_audit` | `system/audit.php` | **Sistema → Auditoría** (`view_audit`, hoy solo superadmin). Aviso de intentos fallidos seguidos (si los hay); recuadros (acciones y fallidas en 24 h, cuenta más activa en 7 días, desde cuándo hay registro); filtros desde/hasta, persona, módulo, acción, búsqueda y "Solo fallidas", en la URL con la página; tabla de 50 en 50 con fecha, quién y su rol, qué hizo, sobre qué, resultado y desde dónde (IP y navegador); **Ver detalle** con lo que cambió (antes y después), los datos y el navegador completo (`js/audit.js`). Usa `system_audit_summary` y `system_audit`. |
| `profile` | `profile/` | Perfil propio: nombre y correo. **Sin campo de contraseña**: "Enviarme un código" (acción `request_password_code` de `index.php`) manda el código al correo registrado y sigue en `recuperar.php`. |

## Navegación y permisos

El menú y la lista de vistas permitidas se arman en `index.php` con los **permisos** de la cuenta (`GET /users/me`), no con el nombre del rol: cada enlace dice qué permiso pide (`permission`, basta con uno) o si es solo del superadmin (`superadmin`), y `menuDeLaCuenta()` quita lo demás. Así un rol nuevo creado en Seguridad → Roles ve lo que sus permisos le abren. El menú se agrupa en **módulos desplegables** (`<details>`) para no ocupar toda la barra lateral: **Manejo estudiantil**, **Trazabilidad**, **Histórico**, **Seguridad** y **Sistema**. El módulo que contiene la pantalla abierta arranca desplegado. Un elemento con `group` es un módulo y uno con `view`, un enlace; `vistasDelMenu()` aplana el menú para validar la vista pedida. Al iniciar sesión se abre la **pantalla de inicio**: el Dashboard; si la cuenta no lo tiene, Participación (decano y director de programa); si tampoco, Progreso por programa; si tampoco, la primera opción del menú. Si se pide una vista que no está en el menú, se abre esa primera opción con el aviso "No tienes permiso".

Dentro de las pantallas, los botones que cambian datos se muestran solo con su permiso: en PHP con `tienePermiso()` (`api_client.php`) y en JS con `can()` (`shared/js/permissions.js`). Sin `upload_excel` no aparecen los enlaces a Importar Excel y los avisos dicen que se espera al director de currículo.

| Rol | Menú |
|---|---|
| `superadmin` | Dashboard; Participación; **Manejo estudiantil** (Matriculados, ESE, CORHUILA, Importar Excel, Estudiantes y Cursos); **Trazabilidad** (Progreso por programa y Por estudiante); **Histórico** (Importaciones y Cursos eliminados); **Seguridad** (Usuarios, Crear cuenta, Roles, Permisos y Facultades); **Sistema** (Consumo de servicios, Estado del sistema y Auditoría); y Mi perfil. |
| `director_curriculo` | Dashboard; Participación; **Manejo estudiantil** (ESE, CORHUILA, Importar Excel, Estudiantes y Cursos); **Trazabilidad** (Progreso por programa y Por estudiante); **Histórico** (Importaciones, solo consulta); y Mi perfil. |
| `directivo` | Dashboard; Participación; **Manejo estudiantil** (ESE, CORHUILA, Estudiantes y Cursos); **Trazabilidad** (Progreso por programa y Por estudiante); **Histórico** (Importaciones); y Mi perfil. Todo de solo lectura. |
| `decano` y `director_programa` | Participación, **Manejo estudiantil** (Estudiantes), **Trazabilidad** (Progreso por programa y Por estudiante) y Mi perfil, todo con solo sus programas. Al entrar se abre Participación. |
| `estudiante` | No inicia sesión. |

**La API es la autoridad de los permisos:** ocultar una opción en PHP no reemplaza la autorización del backend. Por ejemplo, `data.php` rechaza `course_create` sin `manage_courses` y `course_restore` para quien no es superadmin, y la API también lo exige. El alcance del decano y del director de programa lo aplica solo la API.

## Flujo de datos

1. `login.php` envía las credenciales a `POST /auth/login`. PHP regenera la sesión y guarda el token y el usuario **en el servidor**, nunca en `localStorage`.
2. Cada visita a `index.php` consulta `GET /users/me` y guarda en la sesión el usuario con sus `permissions`: con ellos se arman el menú y los botones, y `data.php` revisa cada consulta. Si el superadmin cambia los permisos de un rol, se notan al recargar.
3. Las pantallas con datos (Matriculados, Dashboard, Progreso por programa, Por estudiante, ESE, CORHUILA, Estudiantes, Cursos, Cursos eliminados y las cinco de Seguridad) cargan su `js/main.js`.
   - Las de Seguridad llaman a `partials/shared/admin.php`, que solo atiende al superadmin.
   - Ese JS llama a `partials/shared/data.php?resource=…`, que valida y reenvía a la API con el token.
   - Si la API responde `401`, se cierra la sesión y se vuelve al login.
4. Los cambios hechos desde JS (asignar programa, recalcular, crear, eliminar o habilitar un curso, inscribir, quitar estudiante) son POST al proxy con el encabezado `X-CSRF-Token`.
5. Los formularios PHP (perfil, subir Excel, subir matriculados, desactivar o restaurar importaciones) llevan `csrf_token` y los procesa `index.php`. Crear, editar y desactivar cuentas ya no pasan por `index.php`: van por `admin.php`.
6. **Versión de los archivos:** `index.php` pide los estilos y el JavaScript con la fecha del archivo (`conVersion()`: `main.js?v=…`) y escribe un `<script type="importmap">` (`mapaDeModulos()`) con todos los `.js` de `partials/` versionados, para que los `import` entre módulos también la lleven. Así, después de cada actualización el navegador descarga lo que cambió y nadie tiene que recargar con Ctrl + F5.
7. Los filtros se reflejan en la URL (`history.replaceState`), así que recargar la página o compartir el enlace conserva el periodo, el nivel y el programa. En CORHUILA, entrar o salir de un programa usa `history.pushState`, así que **Atrás** del navegador vuelve a la vista anterior.

## Confirmaciones

Las acciones de riesgo (eliminar, desactivar) y las de recuperación (habilitar, restaurar) se confirman con la **ventana propia** `window.appConfirm` (`dashboard.js`), no con la alerta del navegador.

- Muestra un título, la explicación y un recuadro con los datos.
- El botón es rojo (`danger`) para eliminar o desactivar, y verde (`primary`) para habilitar o restaurar.
- Esc, un clic fuera o Cancelar la cierran sin hacer nada.

| Desde | Cómo se usa |
|---|---|
| Módulos ES | `confirmAction(...)`, de `shared/js/confirm.js`. |
| Formularios PHP | `data-confirm`, más `data-confirm-title`, `data-confirm-label` y `data-confirm-tone`, todos opcionales. |

**Eliminar para siempre** (Seguridad) usa `confirmPermanentDelete` (`shared/js/admin.js`): una ventana roja que avisa que no se puede deshacer y pide **escribir el nombre exacto** del registro (el usuario de la cuenta, el código del rol o del permiso, o el nombre de la facultad). Si no coincide, no se envía nada.

## Sesiones y seguridad

- La sesión PHP dura 8 horas, igual que el token. La cookie es `HttpOnly` y `SameSite=Lax`.
- Hay un token CSRF por sesión en los formularios y en los POST del proxy.
- El proxy valida los formatos (periodo, nivel, ids y largo de los textos) antes de llamar a la API.
- `logout.php` llama a `POST /auth/logout` antes de cerrar la sesión PHP, así el token deja de servir de inmediato (desde el paso 5b de roles; antes seguía válido hasta vencer).
- Cada llamada a la API lleva la IP y el navegador reales (`X-Client-IP`, `X-Client-Agent`). La API solo les cree si llegan desde `TRUSTED_PROXIES`.

## Requisitos y ejecución local

- PHP 7.4 o posterior con cURL.
- La API debe estar en `http://127.0.0.1:8000`, que es el valor de `API_BASE_URL` en `front/api_client.php`. Cámbialo si usas otro host o puerto.
- Desde la **raíz del repositorio** (la carpeta que contiene `front/`):

```powershell
php -S 127.0.0.1:8081 -t .
```

Abre `http://127.0.0.1:8081/front/login.php`. En Apache/Laragon usa la raíz del repositorio como *document root*.

Para subir archivos de hasta 30 MB, ajusta `php.ini` y reinicia el servidor web:

```ini
upload_max_filesize = 30M
post_max_size = 32M
```

## Comprobación local

```powershell
Get-ChildItem .\front -Recurse -Filter *.php | ForEach-Object { php -l $_.FullName }
```

```powershell
node --check .\front\dashboard.js
```

La prueba funcional necesita la API encendida, una cuenta activa y una sesión iniciada en `front/login.php`.
