# Bitácora de cambios

> Volver a la [documentación del proyecto](../README.md).

Registro ordenado de los cambios hechos al proyecto tras la revisión técnica de noviembre de 2026.
Cada entrada explica **qué** se cambió, **dónde** y **por qué**, para poder rastrear o revertir decisiones.

## Convenciones

- Una entrada por cambio, numerada en el orden en que se aplicó: `NNN-descripcion-corta.md`.
- Cada entrada indica la fase del plan de mejoras a la que pertenece.
- Las rutas de archivos son relativas a la raíz del repositorio **en la rama `dev`** (donde vive el código); esta rama `docs` solo contiene documentación.
- Cada fase se publicó como un commit en `dev`: fase 1 `4c7dd04`, fase 2 `9ff838b`, fase 3 `85ed289`, fase 4 `b834696`, fase 5 `2ae0476`.

## Plan de mejoras

| Fase | Contenido | Estado |
|---|---|---|
| 1 | Higiene del repositorio, `.env.example`, logging y script de tareas | Completada |
| 2 | Caché del dataset del dashboard por importación | Completada |
| 3 | Enum de estados, limpieza de archivos de compatibilidad, errores uniformes | Completada |
| 4 | División de `DashboardService`, puntajes por clave, `Base` y migraciones en `core` | Completada |
| 5 | Identidad de programas, semestres, regla del global y calidad de datos | Completada |
| 6 | Ajustes de seguridad, CI y frontend | En curso |

## Índice

| # | Fase | Cambio |
|---|---|---|
| 001 | 1 | [Sacar `core/.env` de git y ampliar `.gitignore`](001-env-fuera-de-git.md) |
| 002 | 1 | [Plantilla `.env.example`](002-env-example.md) |
| 003 | 1 | [Configuración de logging](003-logging.md) |
| 004 | 1 | [Script de tareas `tasks.ps1`](004-script-de-tareas.md) |
| 005 | 1 | [Actualización de la documentación de arranque](005-documentacion-arranque.md) |
| 006 | 2 | [Caché en memoria del dataset del dashboard](006-cache-dataset-dashboard.md) |
| 007 | 2 | [Memoizar `normalized_key`](007-memoizar-normalized-key.md) |
| 008 | 2 | [Tests de la caché, benchmark y ajuste de `tasks.ps1 test`](008-tests-y-benchmark-fase-2.md) |
| 009 | 3 | [Enum `ImportStatus` y constantes del dashboard](009-enum-estados-importacion.md) |
| 010 | 3 | [Sesión de BD en `core` y eliminación de archivos de compatibilidad](010-sesion-bd-y-shims.md) |
| 011 | 3 | [Errores uniformes: `ApplicationError` y `HTTPStatus`](011-errores-uniformes.md) |
| 012 | 3 | [Correcciones a `tasks.ps1` (errores de la entrada 004)](012-correcciones-tasks-ps1.md) |
| 013 | 4 | [`Base` del ORM y migraciones fuera del módulo `security`](013-base-y-migraciones-en-core.md) |
| 014 | 4 | [Competencias en un solo lugar y puntajes por clave](014-competencias-y-puntajes-por-clave.md) |
| 015 | 4 | [División de `DashboardService`](015-division-dashboard-service.md) |
| 016 | 4 | [TD PROGRAMAS sin encabezado y verificación de regresión](016-td-programas-sin-encabezado-y-regresion.md) |
| 017 | 5 | [Unificación de programas por nombre normalizado](017-unificacion-de-programas.md) |
| 018 | 5 | [Migración `0004_unify_programs`](018-migracion-0004-programas.md) |
| 019 | 5 | [Semestres normalizados](019-semestres-normalizados.md) |
| 020 | 5 | [Reporte de calidad de datos, regla del global y verificación](020-calidad-de-datos-y-regla-global.md) |
| 021 | 6 | [Interacciones del dashboard frontend](021-dashboard-frontend-interacciones.md) |
| 022 | 6 | [Promedio general del dashboard y contraste con Power BI](022-promedio-general-dashboard.md) |
| 023 | 7 | [Redefinición del proyecto: comparación ESE + CORHUILA](023-redefinicion-ese-corhuila.md) |
| 024 | 7 | [Escala común de niveles y 4 competencias comparables](024-escala-comun-de-niveles.md) |
| 025 | 8 | [Fuente, periodo y momento; un activo por espacio](025-fuente-periodo-y-momento.md) |
| 026 | 9 | [Identidad por correo y programa de CORHUILA desde ESE](026-identidad-por-correo.md) |
| 027 | 9.1 | [Identidad por documento con correos como alias, búsqueda del programa y Momento 4](027-identidad-por-documento-y-momento-4.md) |
| 028 | 10 | [Importación del Excel de CORHUILA y copia de seguridad con un comando](028-importacion-corhuila.md) |
| 029 | 11 | [Dashboard comparativo, cruce por nombre completo y programa manual](029-dashboard-comparativo-y-programa-manual.md) |
| 030 | 12 | [Frontend en módulos, dashboard lado a lado y módulos ESE y CORHUILA](030-frontend-modular-y-dashboard-lado-a-lado.md) |
| 031 | 13a | [Estudiantes por nivel, filtros por periodo y "Ver módulo" con filtros](031-estudiantes-por-nivel-y-filtros-por-periodo.md) |
| 032 | 13b | [Cursos por nivel y materia, eliminación lógica con auditoría y restauración del administrador](032-cursos-por-nivel-y-materia-y-eliminacion-logica.md) |
| 033 | Operación | [Copia diaria solo con cambios y vaciado de la base para empezar desde cero](033-respaldo-diario-y-vaciado.md) |
| 034 | Interfaz | [Menú lateral con scroll y ventana de confirmación propia](034-menu-con-scroll-y-confirmacion-propia.md) |
| 035 | 14 | [Matriculados como fuente principal de CORHUILA: programa, documento, semestre y doble programa](035-matriculados-como-fuente-principal.md) |
| 036 | 15 | [Filtros, búsqueda y detalle por programa en CORHUILA](036-filtros-y-detalle-por-programa-en-corhuila.md) |
| 037 | 16 | [ESE y CORHUILA con los mismos componentes: filtros, resumen con gráfica y programas](037-ese-y-corhuila-con-los-mismos-componentes.md) |
| 038 | Roles 1a | [Roles y permisos en la base, facultades y eliminación en dos pasos](038-roles-permisos-y-facultades.md) |
| 039 | Roles 1b | [Menú por módulos y pantallas de Seguridad](039-menu-por-modulos-y-pantallas-de-seguridad.md) |
| 040 | Roles 2 | [Menú por permisos, solo lectura, Histórico y Programas](040-menu-por-permisos-historico-y-programas.md) |
| 041 | Roles 3a | [Progreso por programa y promedio estricto](041-progreso-por-programa-y-promedio-estricto.md) |
| 042 | Roles 3b | [Trazabilidad por estudiante](042-trazabilidad-por-estudiante.md) |
| 043 | Roles 4 | [Estudiantes con el alcance del decano y del director de programa](043-estudiantes-con-alcance.md) |
| 044 | Ajustes de trazabilidad | ["A la espera" frente a "Sin datos" y Por estudiante como tabla](044-a-la-espera-y-por-estudiante-como-tabla.md) |
| 045 | Arreglos | [Programa más bajo por prueba y contraseña con código al correo](045-programa-mas-bajo-y-contrasena-con-codigo.md) |
| 046 | Arreglos | [Nivel con datos en Estudiantes, recuadros de participación, nota del «Estricto» y prueba no presentada](046-nivel-con-datos-participacion-y-nota-del-estricto.md) |
| 047 | Roles 5a | [Sistema: consumo de los servicios y estado del sistema](047-sistema-consumo-y-estado.md) |
| 048 | Roles 5b | [Auditoría: quién hizo qué](048-auditoria.md) |
| 049 | Pedido del director | [Participación por programa](049-participacion-por-programa.md) |
| 050 | Pedido del usuario | [Participación para el decano y el director de programa](050-participacion-con-alcance.md) |
| 051 | Pedido del usuario | [Quiénes no presentaron, y filtros por prueba y estado](051-quienes-no-presentaron-y-filtros.md) |
| 052 | Arreglo | [El navegador siempre toma los archivos nuevos](052-version-de-archivos.md) |

