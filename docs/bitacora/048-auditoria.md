# 048. Auditoría: quién hizo qué

**Fecha:** 4 de diciembre de 2026
**Fase:** Roles, paso 5b
**Rama de código:** `dev` (commit `1d72f5c`)

## Por qué

El paso 5 se partió en dos: el 5a dio el consumo y el estado del sistema ([bitácora 047](047-sistema-consumo-y-estado.md)); este paso da la **auditoría**. Hasta ahora solo quedaba constancia de las eliminaciones permanentes (`deletion_log`, sin pantalla) y de quién borró o restauró cursos e importaciones. Nada guardaba los inicios de sesión ni las ediciones.

La propuesta se aprobó tal cual. Las decisiones quedaron así:

| Decisión | Valor |
|---|---|
| Cuánto se guarda | 2 años. |
| Muchos intentos fallidos | Solo se avisan en la pantalla; la cuenta no se bloquea (el bloqueo sigue pendiente en la fase 6). |
| Consultas de datos de estudiantes | No se registran por ahora. |
| Exportar a CSV | No por ahora. |

## Qué cambió

### API

**Tabla `audit_log`** (migración `0019_audit_log`)

Una fila por acción con:

- cuándo;
- quién: el id de la cuenta y una **copia** del nombre y del rol, porque la cuenta puede borrarse o cambiar de rol después;
- la acción (`user.update`) y su módulo (`users`);
- sobre qué: tipo, id y nombre legible;
- si salió bien o falló;
- el detalle: los campos que cambiaron (antes y después) y los datos de la acción;
- la IP y el navegador.

Nunca se guardan contraseñas, códigos ni tokens. La migración copia los registros que ya había en `deletion_log` como acciones "Eliminó … permanentemente", para que la historia quede completa. `deletion_log` sigue igual y se sigue llenando.

**Registro** (`modules/audit/recorder.py`)

- Cada servicio llama a `record_event` **antes** de su `commit`: la acción y su registro se guardan juntos. Si la acción falla, no queda registro.
- Los intentos fallidos (inicio de sesión, código de contraseña, Excel que no se pudo leer) se guardan con "Fallida" y su motivo, y se confirman antes de responder con el error.
- `record_permanent_deletion` escribe en `deletion_log` y en la auditoría.
- Una vez al día, con la siguiente acción, se borra lo que pasa de 2 años.

**Qué se registra** (`modules/audit/catalog.py`)

| Módulo | Acciones |
|---|---|
| Sesión | Inició sesión; **intentó iniciar sesión** (con el usuario escrito y el motivo: no existe, contraseña incorrecta, cuenta o rol desactivado); cerró sesión. |
| Contraseñas | Pidió un código (o escribió un correo que no está registrado); escribió un código errado, vencido o sin intentos; cambió su contraseña. Cuando es el superadmin: envió un código a otra cuenta y cambió su contraseña. |
| Cuentas | Crear, editar (nombre, correo, usuario, rol, facultades y programas, con antes y después), editar el perfil propio, desactivar, reactivar y eliminar. |
| Roles | Crear, editar (con los permisos agregados y quitados), desactivar, reactivar y eliminar. |
| Permisos | Crear, editar, desactivar, reactivar y eliminar. |
| Facultades | Crear, editar (con los programas agregados y quitados), desactivar, reactivar y eliminar. |
| Importaciones | Importar un Excel (fuente, periodo y filas; o fallida con el motivo), desactivar, restaurar (y cómo quedó), asignar el programa de un estudiante y volver a cruzar CORHUILA con ESE. |
| Matriculados | Importar (periodo, filas, estudiantes, rechazadas, repetidas y si reemplazó al anterior). |
| Cursos | Crear, eliminar, restaurar, inscribir estudiantes (cuántos) y sacar a uno. |

Las consultas no se registran. "Leer Excel" (`/excel/read`) tampoco, porque no guarda nada.

Para saber quién lo hizo, varios servicios piden ahora la cuenta que actúa: reactivar cuentas, roles, permisos y facultades; crear y editar roles y permisos; editar facultades; volver a cruzar CORHUILA y sacar a un estudiante de un curso. Sus rutas ya la tenían; ahora se la pasan.

**La IP real** (`modules/audit/origin.py`)

El navegador no habla con la API: habla con PHP, y PHP llama a la API. Por eso la API veía siempre `127.0.0.1`.

- `front/api_client.php` envía la IP y el navegador reales en `X-Client-IP` y `X-Client-Agent` (sin caracteres de control y con 255 caracteres como máximo).
- La API solo les cree si la petición llega desde una dirección de confianza: **`TRUSTED_PROXIES`** en `core/.env`, por defecto `127.0.0.1,::1`. Si no, usa la dirección que ve.
- Un middleware ASGI deja el origen en una `ContextVar` que los servicios leen sin recibir la petición. Llega también a lo que corre en otro hilo (`run_in_threadpool`).

**Permiso y rutas**

- Permiso de sistema nuevo, **`view_audit`** ("Ver la auditoría"). La migración `0019` lo crea y se lo da solo al superadmin. En Seguridad → Permisos aparece en el grupo Administración.

| Ruta | Qué devuelve |
|---|---|
| `GET /audit` | Las acciones, de la más reciente a la más antigua, de 50 en 50 (`offset`, `limit` hasta 200). Filtros: `since` y `until` (ISO 8601), `actor` (id de la cuenta o `none` para las acciones sin cuenta), `module`, `action`, `failed_only` y `q` (busca en el nombre, en "sobre qué" y en la IP). Cada acción trae su texto, el rol con su nombre, los cambios, los datos, la IP y el navegador resumido ("Chrome en Windows"). |
| `GET /audit/summary` | Acciones y fallidas en 24 horas, inicios de sesión fallidos, la cuenta más activa en 7 días, los **intentos fallidos seguidos** (5 o más de un mismo usuario o IP en 15 minutos, en las últimas 24 horas), las opciones de los filtros (módulos con sus acciones y personas con cuántas acciones tienen), los días que se conserva y desde cuándo hay registros. |

**Otros**

- `scripts/backup_db.py` ignora `audit_log` al decidir si hubo cambios: cada inicio de sesión la cambia, y un cambio de datos cambia también su propia tabla.
- `scripts/reset_db.py` no vacía `audit_log`.

### Frontend

- **Sistema → Auditoría** (`partials/system/audit.php` y `js/audit.js`), con `view_audit`; hoy solo la ve el superadmin.
  - Arriba, si los hay, los intentos fallidos seguidos: "6 intentos con el usuario «x» entre 3:00 y 3:10 p. m.". Solo avisa; dice que si no fue la persona se le cambie la contraseña.
  - Recuadros: acciones en 24 horas, fallidas (con los inicios de sesión fallidos), la cuenta más activa en 7 días y desde cuándo hay registro.
  - Filtros: desde y hasta (días en hora local), persona, módulo, acción (según el módulo), búsqueda y "Solo fallidas". Van en la URL, con la página.
  - Tabla: fecha, quién y su rol, qué hizo y en qué módulo, sobre qué, resultado (las fallidas en rojo, con su motivo) y desde dónde (IP y navegador).
  - **Ver detalle:** qué cambió (campo, antes y después), los datos de la acción y la fecha, la IP y el navegador completos.
- `data.php`: recursos `system_audit` (valida cada filtro) y `system_audit_summary`, con `view_audit`.
- `api_client.php`: `cabecerasDeOrigen()` agrega `X-Client-IP` y `X-Client-Agent` a cada llamada.
- **`logout.php` ahora llama a `POST /auth/logout`** antes de cerrar la sesión PHP. Antes el token seguía sirviendo en la API hasta vencer (8 horas) y la auditoría no podía anotar "Cerró sesión". Era un pendiente de la fase 6.

## Verificación

- **Pruebas:** 265 pasan (eran 245). Las nuevas (`test_audit.py`) cubren:
  - que la IP y el navegador se tomen de PHP solo desde una dirección de confianza, que una IP inválida se descarte y que el origen llegue a lo que corre en otro hilo;
  - el inicio y cierre de sesión, y los tres motivos de un intento fallido, sin la contraseña;
  - los códigos de contraseña (correo no registrado, código errado, cambio propio y del superadmin), sin el código ni la contraseña;
  - cada acción sobre una cuenta con lo que cambió, y que un cambio rechazado no deje registro;
  - los permisos agregados y quitados de un rol, y los programas de una facultad;
  - importar, desactivar y restaurar un Excel, un Excel que no se pudo leer, y crear un curso, inscribir y sacar a un estudiante;
  - los filtros, la búsqueda y las páginas; el resumen con los intentos seguidos; y el borrado de lo que pasa de 2 años;
  - que las dos rutas pidan `view_audit` y que solo lo tenga el superadmin.

  También se actualizaron la cadena de migraciones (`0019` sube, copia `deletion_log` y baja), la comparación del catálogo con las migraciones y las pruebas cuyos servicios ahora piden la cuenta que actúa.
- **MySQL local:** respaldo `antes-0019`, migración `0019` aplicada: se copiaron los 39 registros de `deletion_log` y `view_audit` quedó solo en el superadmin.
- **Navegador**, con cuentas de prueba:
  - **Superadmin:** el menú Sistema trae **Auditoría**. Un intento con contraseña errada quedó como "Fallida · Contraseña incorrecta", con la IP y "Chrome en Windows" (el navegador llegó por PHP). Al editar el nombre de una cuenta en Seguridad → Usuarios, el detalle mostró "Nombre: antes → después". "Solo fallidas" y el filtro por módulo funcionan y quedan en la URL.
  - **Directivo:** no ve Auditoría. El enlace directo lo lleva al Dashboard con "No tienes permiso", y `data.php` responde `403` a los dos recursos.
  - **Cerrar sesión:** quedó "Cerró sesión" y el token quedó revocado en la API.
  - Arreglos de la pantalla durante la prueba: la tabla del detalle tomaba el ancho mínimo de las tablas (620 px) y se encimaba; y la etiqueta oculta "Detalle" del encabezado ensanchaba la página.
- **Limpieza:** se eliminaron las cuentas de prueba (`deletion_log` suma 3 registros).
- **Registros de prueba marcados:** a pedido del usuario, las acciones de las pruebas se dejan en la auditoría pero **dicen que fueron pruebas apoyadas en Claude**, para que nadie las confunda con actividad real. En la base local:
  - `audit_log`, filas 5 a 48: las eliminaciones de cuentas y facultades de prueba de pasos anteriores (copiadas de `deletion_log`) y las acciones de esta verificación. En "Quién" dicen "Pruebas apoyadas en Claude (paso …)" o, si las hizo una cuenta de prueba, "Prueba Superadmin (pruebas apoyadas en Claude)".
  - `deletion_log`: las 38 eliminaciones de prueba, que decían "Limpieza de pruebas (Claude, …)", ahora dicen "Pruebas apoyadas en Claude (…)". Las bitácoras anteriores citan el nombre viejo.
  - Todas llevan en el detalle la nota "Prueba hecha con apoyo de Claude (asistente de IA) al revisar: … No es actividad real de una persona."
  - En adelante, las cuentas de prueba se crean con "(pruebas apoyadas en Claude)" en el nombre, así sus acciones salen marcadas desde el principio.
- **Prueba intermitente (anterior a este paso):** `test_restore_deactivated_import_with_audit` falló una vez y no volvió a fallar. Genera el mismo Excel dos veces y espera que la segunda subida se rechace por repetida. Pero el archivo guarda la hora de creación: si entre las dos pasa un segundo, cambia, y la subida no se reconoce como repetida. Se comprobó generando el libro dos veces con un segundo de diferencia.

## Para actualizar otro equipo

En `back\api-reader-excel`, después de traer el código:

1. `.\tasks.ps1 backup -Label antes-0019`
2. `.\tasks.ps1 migrate`: aplica `0019`. **Sin esto nadie puede iniciar sesión**, porque cada inicio de sesión se anota en `audit_log`.
3. `.\tasks.ps1 run`. Como superadmin, abrir **Sistema → Auditoría** para comprobar.

Este paso no trae librerías nuevas (`install` no hace falta, pero no estorba). Si el front en PHP corre en **otro equipo**, agrega su IP a `TRUSTED_PROXIES` en `core\.env`; si no, la auditoría guarda la IP del servidor PHP en vez de la de cada persona.

Queda anotado también en el [Manual de instalación](../manuales/02-manual-de-instalacion.md) (sección 10) y en [Instalación y operación](../03-instalacion-y-operacion.md) ("Actualizar a una versión nueva").

## Pendiente

- Bloquear una cuenta tras varios intentos fallidos (fase 6). Hoy solo se avisa.
- Si hace falta por protección de datos: registrar quién **consultó** datos de estudiantes (Estudiantes y la trazabilidad).
- Exportar la auditoría a CSV.
- Arreglar la prueba intermitente: generar el Excel una vez y reutilizar los mismos bytes.
