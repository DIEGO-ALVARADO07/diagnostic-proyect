# 047. Sistema: consumo de los servicios y estado del sistema

**Fecha:** 4 de diciembre de 2026
**Fase:** Roles, paso 5a
**Rama de código:** `dev` (commit `fb2d255`)

## Por qué

Desde el inicio de la reorganización de roles, el usuario pidió que el superadmin tuviera **módulos técnicos**: ver qué tan saturados están los servicios, cuál necesita apoyo y cuánto consume cada uno. El paso 5 se partió en dos:

- **5a (esta bitácora):** consumo y carga.
- **5b (pendiente):** auditoría de quién hizo qué.

La propuesta se aprobó tal cual. Las decisiones abiertas quedaron así:

| Decisión | Valor |
|---|---|
| CPU y memoria | Con `psutil` (dependencia nueva). |
| Cuánto se guarda el consumo | 90 días. |
| "Necesita apoyo" | p95 de más de 2 s, o más del 5 % de errores 5xx. |
| Rangos | 24 horas, 7, 30 y 90 días. La propuesta decía "última hora", pero el consumo se guarda por hora: el rango más corto es de 24 horas. |

## Qué cambió

### API

**Medición de cada petición**

- `modules/system/middleware.py` es un middleware ASGI puro, registrado en `create_app`. De cada petición anota:
  - el método y la **plantilla** de la ruta (`/courses/{course_id}`, no el id);
  - el rol, el código de respuesta, el tiempo y los bytes enviados.
- El rol lo deja `get_current_account` en `request.state.account_role`. Sin sesión (login, código de contraseña, salud) queda `anonimo`.
- Las direcciones que no existen se juntan en `(sin ruta)`, para que no crezca la tabla.

**Guardado**

- `modules/system/collector.py` suma en memoria por hora, método, ruta y rol.
- Cada minuto guarda en `service_metrics`, en otro hilo, sin hacer esperar la respuesta. También guarda justo antes de consultar el consumo.
- Si la base falla, lo acumulado vuelve a la memoria para el siguiente intento.
- Una vez al día borra lo que pasa de 90 días.

**Tabla `service_metrics`** (migración `0018_service_metrics`)

- Una fila por hora, ruta, método y rol, con peticiones, rechazos 4xx, errores 5xx, tiempo total y máximo y bytes enviados.
- Guarda también un **histograma** de tiempos (`le_100` … `gt_5000` ms). Con él se calcula el p95 de cualquier rango sin guardar cada petición.

**Servicios**

`modules/system/catalog.py` agrupa las rutas por cómo empiezan:

| Servicio | Rutas |
|---|---|
| Autenticación y contraseñas | `/auth/*` y `/users/{id}/password/*` |
| Seguridad | Usuarios, roles, permisos y facultades |
| Dashboard, ESE y CORHUILA | El resto de `/excel/*` |
| Importar Excel e importaciones | Importar, leer y administrar importaciones |
| Trazabilidad | `/excel/dashboard/trace/*` y `/excel/dashboard/progress*` |
| Estudiantes | `/excel/dashboard/students` |
| Cursos | `/courses/*` |
| Matriculados | `/enrollment/*` |
| Sistema | `/system/*` y `/health` |
| Otras rutas | Lo demás |

**Permiso y rutas**

- Permiso de sistema nuevo, **`view_system`** ("Ver el sistema"). La migración `0018` lo crea y se lo da solo al superadmin.
- En Seguridad → Permisos aparece en el grupo Administración.

| Ruta | Qué devuelve |
|---|---|
| `GET /system/usage?range=24h\|7d\|30d\|90d` | Totales, el servicio más lento y una fila por servicio: peticiones, porcentaje, tiempo medio, p95, máximo, 5xx, 4xx, bytes y **"Necesita apoyo" con el motivo**. También las peticiones por hora (24 h y 7 días) o por día (30 y 90), las 10 rutas más lentas y las peticiones por rol. |
| `GET /system/status` | El proceso de la API, el servidor, MySQL, la caché del dashboard, el correo, el registro de consumo y los **avisos**. |

`GET /system/status` trae:

| Parte | Datos |
|---|---|
| Proceso de la API | Encendida desde, tiempo encendida, memoria, CPU, hilos, PID y Python. |
| Servidor | CPU, núcleos, memoria y disco. |
| MySQL | Tiempo de respuesta, versión, conexiones abiertas y máximas, conexiones de la API en uso, tamaño total y las 10 tablas más grandes. |
| Caché del dashboard | Entradas, aciertos y fallos. Se agregaron contadores a `DashboardDatasetCache`. |
| Correo | Si el servidor SMTP responde, o si los correos se guardan en archivos (outbox). |
| Registro de consumo | Pendientes en memoria, último guardado, filas guardadas y desde cuándo. |

Los avisos se dan cuando:

- la CPU llega al 85 % o la memoria al 90 %;
- queda 10 % de disco o menos;
- la base no responde o tarda 500 ms o más;
- MySQL usa el 80 % o más de sus conexiones;
- el correo no responde o no está configurado.

**Otros**

- `psutil==7.2.2` en `requirements.txt`.
- `scripts/reset_db.py` no vacía `service_metrics`.
- `scripts/backup_db.py` la ignora al decidir si hubo cambios: cambia sola, como las sesiones.

### Frontend

- Módulo nuevo **Sistema** en el menú, con **Consumo de servicios** y **Estado del sistema**. Los dos piden `view_system`; hoy solo los ve el superadmin.
- `data.php`: recursos `system_usage` (valida el rango) y `system_status`, con `view_system`.

**Consumo de servicios** (`partials/system/usage.php` y `js/usage.js`):

- Rango en la URL (`&range=7d`) y botón Actualizar.
- Recuadros: peticiones y datos enviados, tiempo medio, porcentaje de errores del servicio (naranja si pasa del 5 %) y el servicio más lento.
- Barras de peticiones por hora o por día, con los errores 5xx en rojo; al pasar el mouse sale el detalle.
- Tabla por servicio. Las filas que necesitan apoyo van resaltadas, con la etiqueta y el motivo.
- Las 10 rutas más lentas y las peticiones por rol.
- Una nota explica el p95, los umbrales y que los rechazos 4xx no cuentan como falla.

**Estado del sistema** (`partials/system/status.php` y `js/status.js`):

- Avisos arriba, o "Todo en orden".
- Recuadros: procesador, memoria, disco libre y tiempo de respuesta de la base.
- Detalle de la API, MySQL, la caché, el correo, las 10 tablas más grandes y el registro de consumo.
- Se actualiza sola cada 30 segundos mientras la pestaña está a la vista.

## Verificación

- **Pruebas:** 245 pasan (eran 227). Las nuevas (`test_system.py`) cubren:
  - el servicio de cada ruta, el p95 desde el histograma y sus etiquetas;
  - que el guardado sume por hora, ruta y rol, y que otra hora sea otra fila;
  - el borrado de lo que pasa de 90 días;
  - que un guardado fallido conserve los datos, y el guardado cada minuto;
  - que el middleware anote la plantilla de la ruta, el rol, los 4xx, las rutas que no existen y los errores no manejados como 5xx;
  - el resumen por servicio, ruta, rol y hora, con "Necesita apoyo" por lentitud y por errores;
  - los rangos por día y el rango vacío;
  - el estado con SQLite, el correo en outbox y el correo que no responde;
  - que las dos rutas pidan `view_system` y que solo lo tenga el superadmin.

  También se actualizaron la cadena de migraciones (`0018` sube y baja) y la comparación del catálogo con las migraciones.
- **MySQL local:** respaldo `antes-0018`, migración `0018` aplicada, `view_system` solo en superadmin.
- **Navegador**, con cuentas de prueba:
  - **Superadmin:** el menú Sistema aparece.
    - **Consumo de servicios** mostró las peticiones de la sesión por servicio, ruta y rol, con las barras por hora.
    - **Estado del sistema** mostró CPU, memoria y disco del equipo, MySQL 8.4.3 con 1 de 151 conexiones, la caché con 77,8 % de aciertos y Mailpit respondiendo.
  - **Directivo:** no ve el menú Sistema. El enlace directo lo lleva al Dashboard con "No tienes permiso", y `data.php` responde `403` a los dos recursos.
- **Limpieza:** se eliminaron las cuentas de prueba. `deletion_log` suma 2 registros, a nombre de "Limpieza de pruebas (Claude, paso 5a)".

## Para actualizar otro equipo

En `back\api-reader-excel`, después de traer el código:

1. `.\tasks.ps1 backup -Label antes-0018`
2. `.\tasks.ps1 install`: descarga `psutil`. **Sin esto la API no arranca.**
3. `.\tasks.ps1 migrate`: aplica `0018`. Sin esto la API arranca, pero no guarda el consumo y las pantallas de Sistema dan error.
4. `.\tasks.ps1 run`. Como superadmin, abrir **Sistema → Estado del sistema** para comprobar.

Queda anotado también en el [Manual de instalación](../manuales/02-manual-de-instalacion.md) (sección 10) y en [Instalación y operación](../03-instalacion-y-operacion.md) ("Actualizar a una versión nueva").

## Pendiente

- **5b, auditoría:** registro de quién hizo qué (inicios de sesión, cambios de cuentas, roles, permisos, facultades, importaciones, matriculados y cursos), con su pantalla.
- Con varios procesos de Uvicorn, cada uno mide lo suyo y todos suman en las mismas filas. "Pendientes en memoria" y la caché son los del proceso que responde.
