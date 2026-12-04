# Manual de administrador

**Sistema:** Diagnóstico académico — comparación ESE + CORHUILA
**Para:** el superadmin (administración funcional) y quien opera el servidor
**Versión:** 2 de diciembre de 2026

El uso diario (Dashboard, ESE, CORHUILA, Estudiantes, Cursos) está en el [Manual de usuario](01-manual-de-usuario.md). Este manual cubre lo que **solo el administrador** hace.

---

## 1. Roles

| Rol | Puede |
|---|---|
| **superadmin** | Todo lo del director de currículo, y además: subir y consultar el archivo de **matriculados**, crear y desactivar cuentas, administrar **roles, permisos y facultades**, ver el historial de importaciones, desactivar y restaurar importaciones, ver los cursos eliminados y habilitarlos, y reactivar o eliminar para siempre lo desactivado. |
| **director de currículo** (antes *instructor*) | Importar ESE y CORHUILA; consultar el Dashboard, Participación, ESE y CORHUILA; asignar el programa a los "Sin programa"; ver estudiantes por nivel; crear cursos, agregarles estudiantes y eliminarlos (de forma lógica). Solo cambió el nombre del rol. |
| **directivo** (rector, vicerrector…) | Solo lectura de todo menos la administración: Dashboard, Participación, Trazabilidad (Progreso por programa y Por estudiante), ESE, CORHUILA, Estudiantes, Cursos e Histórico. Usa los filtros, pero no ve botones para crear, subir, asignar ni eliminar. |
| **decano** | Solo lectura de **Participación**, **Estudiantes** y **Trazabilidad** (Progreso por programa y Por estudiante), con los programas de **sus facultades** (puede tener varias). Al entrar se abre Participación. |
| **director de programa** | Solo lectura de **Participación**, **Estudiantes** y **Trazabilidad** (Progreso por programa y Por estudiante), con **sus programas** (puede tener varios). Al entrar se abre Participación. |
| **estudiante** | Rol "invitado": no inicia sesión. Solo sirve para marcar los registros de estudiantes. |

Los roles y sus permisos están guardados en la base. El superadmin tiene siempre todos los permisos; los demás, los que su rol tenga asignados. **El menú de cada cuenta sale de sus permisos:** si en Seguridad → Roles le quitas "Ver cursos" al directivo, Cursos desaparece de su menú al recargar. La lista completa de permisos está en [Seguridad y migraciones](../06-seguridad-y-migraciones.md#roles).

**Menú del superadmin:** Dashboard; Participación; **Manejo estudiantil** (Matriculados, ESE, CORHUILA, Importar Excel, Estudiantes y Cursos); **Trazabilidad** (Progreso por programa y Por estudiante); **Histórico** (Importaciones y Cursos eliminados); **Seguridad** (Usuarios, Crear cuenta, Roles, Permisos y Facultades); **Sistema** (Consumo de servicios y Estado del sistema); y Mi perfil.

Los módulos se despliegan al pulsarlos; el que tiene la pantalla abierta aparece desplegado. Matriculados va primero en Manejo estudiantil porque sin ese archivo los resultados de CORHUILA no tienen programa. Al entrar se abre el Dashboard.

**Principio de auditoría:** eliminar es **en dos pasos**.

1. **Desactivar:** el registro deja de usarse, pero se conserva con **quién y cuándo**.
2. En la lista de desactivados, solo el superadmin puede **reactivarlo** o **eliminarlo para siempre**. La eliminación permanente pide confirmación y deja constancia en el registro de eliminaciones (qué, quién y cuándo).

Vale para cuentas, roles, permisos y facultades. Importaciones y cursos siguen con desactivar y restaurar.

## 2. Seguridad: cuentas, roles, permisos y facultades

Todo está en el módulo **Seguridad** del menú. Cada pantalla tiene su pestaña de **desactivados**, donde solo el superadmin puede **Reactivar** o **Eliminar para siempre**. Eliminar para siempre pide escribir el nombre exacto del registro y no se puede deshacer.

**Orden recomendado la primera vez:** crear las **Facultades** con sus programas → crear las cuentas de decanos y directores.

### Crear una cuenta

**Seguridad → Crear cuenta** → nombre completo, nombre de usuario, correo, **rol** y **contraseña inicial** (al menos 12 caracteres) → **Crear cuenta**.

| Rol | Qué más pide |
|---|---|
| Decano | Marcar **una o varias facultades**. Verá los programas de esas facultades. |
| Director de programa | Marcar **uno o varios programas** (hay buscador). |
| Directivo, director de currículo y roles propios | Nada más. |

Si falta la facultad o el programa, la pantalla lo avisa antes de enviar.

- Entrega la contraseña inicial a la persona por un canal privado y pídele que la cambie en **Mi perfil**.
- No se pueden crear otros superadmin desde la pantalla. El primero se crea al instalar, con `tasks.ps1 bootstrap`.

### Términos de uso: quién crea las cuentas

- Solo el **superadmin** crea cuentas. No hay registro público.
- Cada cuenta se crea con el **respaldo y la autorización** de la institución (por ejemplo, la solicitud de la dependencia o el nombramiento de la persona). El superadmin conserva ese soporte.
- El rol y el alcance (facultades o programas) deben ser los que la autorización indica. Si la persona cambia de cargo, se ajustan; si deja la institución, se desactiva la cuenta.
- La contraseña es personal. Quien recibe la cuenta acepta usarla solo para sus funciones y no compartir los datos de estudiantes que consulte.

### Usuarios

**Seguridad → Usuarios** tiene dos pestañas, con búsqueda y filtro por rol:

| Pestaña | Acciones |
|---|---|
| **Activas** | **Editar:** nombre, correo, usuario, rol, facultades o programas, y la **contraseña**: pulsa **Cambiar contraseña** y le llega un código al correo de esa persona; pídele que te lo dicte, escríbelo en **Verificar código** y, si es correcto, escribe la contraseña nueva dos veces y pulsa **Guardar contraseña** (sus sesiones se cierran). Si no llegó, **Enviar otro código**. No puedes poner una contraseña sin ese código. Tu propia contraseña se cambia desde Mi perfil. **Desactivar:** pide confirmación; la persona pierde el acceso y sus sesiones se cierran, pero la cuenta se conserva. |
| **Desactivadas** | Cuándo se desactivó. **Reactivar:** vuelve a entrar con su contraseña de antes. **Eliminar para siempre:** pide escribir el usuario exacto. |

- Tu propia cuenta no se desactiva ni se elimina, y no puedes cambiarte el usuario ni el rol.
- Al cambiar el rol, el alcance anterior se borra: un decano que pasa a director de programa pierde sus facultades y hay que marcarle sus programas.

### Roles

**Seguridad → Roles** muestra cada rol con su código, si inicia sesión, cuántos permisos y cuántas cuentas tiene.

- **Crear rol:** nombre, descripción, "Puede iniciar sesión" y las casillas de permisos, agrupadas (Consulta, Cursos, Archivos y datos, Usuarios, Administración, Perfil). El código sale del nombre ("Coordinador de bienestar" → `coordinador_de_bienestar`) y no cambia después.
- **Editar:** cambia nombre, descripción, inicio de sesión y permisos. Al superadmin solo se le cambian el nombre y la descripción: tiene todos los permisos siempre.
- **Desactivar:** las cuentas con ese rol dejan de iniciar sesión hasta que se reactive o se les cambie el rol.
- **Eliminar para siempre:** solo los roles propios (no los marcados **Sistema**) y sin cuentas.

Un permiso propio solo marca el rol: para que una pantalla lo revise hace falta programarlo.

### Permisos

**Seguridad → Permisos** muestra cada permiso con su código, su grupo y los roles que lo tienen. Los del **Sistema** se pueden renombrar, pero no desactivar. Los propios se desactivan y, si ningún rol los tiene, se eliminan para siempre. Los permisos se asignan desde **Roles**.

### Facultades

**Seguridad → Facultades** muestra cada facultad con sus programas y cuántos decanos tiene, y arriba cuántos programas tienen o no facultad.

- **Crear facultad / Editar:** nombre y programas, con buscador. Un programa pertenece a **una sola** facultad: si ya es de otra, aparece bloqueado con el nombre de esa facultad.
- **Desactivar:** conserva sus programas y decanos.
- **Eliminar para siempre:** solo sin decanos vinculados; sus programas quedan sin facultad.

**Ejemplo:** crea "Facultad de Ingeniería" con Sistemas y Ambiental. Luego, en Crear cuenta, crea a Laura como **Decano** y marca esa facultad.

## 3. Importaciones de Excel

**Importaciones** muestra **todas** las cargas, con su archivo, fecha, estado y filas.

| Estado | Significado |
|---|---|
| Activa | Es la que se consulta en su espacio: **ESE** tiene una sola activa (trae todo el histórico); **CORHUILA**, una por periodo. |
| Histórica | Se reemplazó por una carga más reciente del mismo espacio. |
| Fallida | El archivo no tenía la estructura esperada (hojas o columnas). No reemplazó a la activa. |
| Desactivada | Se ocultó a propósito. Debajo dice cuándo y por quién. |

### Desactivar

**Desactivar** (con confirmación) oculta la importación en todas las consultas, pero conserva sus datos.

Si desactivas la **activa**, esa prueba queda "a la espera del archivo" hasta que se suba otra o se restaure.

### Restaurar

**Restaurar** (con confirmación) quita la desactivación y guarda quién y cuándo:

- si su prueba y periodo **no tienen otra activa**, **vuelve a ser la activa**;
- si después se subió **otra más reciente**, queda como **histórica** y no reemplaza a la nueva;
- si era fallida, sigue fallida.

Si alguien intenta subir de nuevo un archivo desactivado, el sistema no lo permite y pide restaurarlo desde aquí.

## 4. Cursos eliminados

Los directores de currículo pueden **eliminar** cursos, pero no recuperarlos. **Cursos eliminados** muestra una tabla con cada curso eliminado:

| Columna | Contenido |
|---|---|
| Curso | Materia y nombre. |
| Nivel | N1 a N4. |
| Descripción y Metodología | Tal como se crearon. |
| Estudiantes | Cuántos tenía inscritos (se conservan). |
| Creado | Quién y cuándo. |
| Eliminado | Quién y cuándo. |

**Habilitar** (con confirmación) devuelve el curso a su nivel **con los mismos estudiantes** y registra quién lo habilitó.

Mientras un curso está eliminado, nadie puede crear otro con el mismo nombre en ese nivel y materia: el sistema pide habilitarlo.

## 5. Matriculados y calidad de los datos

### Qué es el archivo de matriculados

Es el Excel oficial de la institución con los estudiantes matriculados en un periodo (por ejemplo, `matriculados_20262_pregrado.xlsx`). Es la **fuente principal** de CORHUILA: de ahí salen el **programa**, el **documento** (tipo y número) y el **semestre** de cada estudiante.

- **Solo el superadmin** lo sube, para que no haya archivos distintos del mismo periodo.
- Se guardan **todas** sus columnas, pero los datos personales (teléfonos, género, estrato, fecha de nacimiento, correo personal) **solo se ven en este módulo**.

### Subir matriculados

1. Entra a **Matriculados**.
2. Elige el **periodo**: solo aparecen el actual y el anterior (`-1` o `-2`).
3. Elige el archivo (`.xlsx`, `.xlsm`, `.xls` u `.ods`, de hasta 30 MB) y pulsa **Subir matriculados**.

El archivo necesita las columnas `PROGRAMA`, `IDENTIFICACION`, `NOMBRES` y `APELLIDOS`. También se leen `COD_PERIODO`, `COD_PENSUM`, `SEMESTRE`, `TIP_IDENTIFICACION`, `CODIGO`, `ESTRATO`, `GENERO`, `FNACIMIENTO`, `TELEFONO`, `MOVIL`, `EMAIL_PERSONAL` y `EMAIL_INSTITUCIONAL`.

Al terminar, el aviso dice:
- cuántos estudiantes y filas se guardaron, y cuántos tienen doble programa;
- cuántas filas se rechazaron (sin documento o sin programa);
- si reemplazó a una carga anterior;
- cuántos resultados de CORHUILA se actualizaron.

| Situación | Qué pasa |
|---|---|
| Ya había un archivo de ese periodo | Lo **reemplaza**. Del anterior queda quién y cuándo lo subió, pero no sus filas. |
| Es el mismo archivo que ya está cargado | No se vuelve a subir. |
| `COD_PERIODO` no coincide con el periodo elegido | Se rechaza. Revisa el periodo. |
| Falta una columna obligatoria | Se rechaza y el aviso dice cuál falta. |
| Un estudiante aparece en dos programas | Se guardan las dos filas (**doble programa**). |
| Una fila está repetida (mismo documento y programa) | Se guarda una sola vez. |

### Consultar matriculados

Las tarjetas de arriba muestran la carga de cada periodo. La tabla trae a todos, de 50 en 50, con:
- **filtros:** Periodo, Programa, Semestre, Tipo de documento, Género y Estrato, cada uno con su conteo;
- **búsqueda** por nombre, documento, código o correo.

Quien tiene doble programa lleva la marca "2 programas".

### Cómo se cruza CORHUILA

Una fila de CORHUILA es de un matriculado **del mismo periodo** si:
1. trae el mismo **documento**, o
2. su **nombre completo** y **uno de sus dos correos** (personal o institucional) coinciden con la **misma** persona.

Si coincide solo el nombre o solo el correo, no se cruza.

Cuando se cruza, la fila toma el programa, el semestre y el documento de matriculados. Si el estudiante está en **dos programas**, su resultado **cuenta en los dos** y en las listas aparece una vez por programa.

**El orden de carga no importa:** si subes CORHUILA antes que matriculados, el cruce se rehace solo al subir matriculados.

### Estudiantes "Sin programa" (CORHUILA)

Si la fila no está en matriculados, el sistema la busca en el histórico de ESE, en este orden:

1. por documento;
2. por **nombre completo** único (si hay homónimos, el correo desempata);
3. por correo.

Con eso toma el programa de su registro de ESE más reciente. Los que no aparecen quedan **"Sin programa"**:

- en el módulo **CORHUILA**, asígnales el programa a mano. Esa asignación **manda sobre matriculados y ESE**;
- **Recalcular cruce** vuelve a buscar a todos. Hazlo después de subir un ESE nuevo.

Con el archivo de 2026-2, 437 de las 439 filas de CORHUILA se cruzaron con matriculados, 2 tomaron el programa de ESE y ninguna quedó sin programa.

### Avisos conocidos

- Los códigos `N`, `N/A` y `P` en los puntajes se tratan como "sin puntaje" y se informan en la auditoría de la importación.
- Algunos nombres de simulacros de ESE traen un espacio al final; el sistema los reconoce igual.

## 6. Mantenimiento del servidor

Estos comandos se ejecutan en PowerShell desde `back\api-reader-excel`.

| Comando | Para qué |
|---|---|
| `.\tasks.ps1 run` | Arrancar la API. |
| `.\tasks.ps1 migrate` | Aplicar las migraciones de una versión nueva. Saca antes un respaldo. |
| `.\tasks.ps1 test` | Comprobar que todo funciona: 283 pruebas, sin tocar la base real. |
| `.\tasks.ps1 backup -Label <nombre>` | Respaldo manual. |
| `.\tasks.ps1 backup-daily` | Respaldo solo si hubo cambios. |
| `.\tasks.ps1 schedule-backup -At 02:30` | Programar el respaldo diario. |
| `.\tasks.ps1 unschedule-backup` | Quitar la tarea programada. |
| `.\tasks.ps1 reset` | Vaciar la base para empezar desde cero. |

## 7. Respaldos

Las copias se guardan en `C:\Users\<usuario>\respaldos\excel_reader`, **fuera del repositorio**. Contienen datos personales: guárdalas con cuidado y no las compartas.

### Respaldo manual

```powershell
.\tasks.ps1 backup -Label antes-0011
```

Hazlo **siempre** antes de una migración o de un cambio grande.

### Respaldo diario automático

```powershell
.\tasks.ps1 schedule-backup -At 02:30
```

- **Solo guarda copia si los datos cambiaron.** Si nadie subió un Excel ni cambió cursos, programas o cuentas, no crea archivo, para no llenar el disco. Iniciar sesión no cuenta como cambio.
- **Cuándo corre:** con tu usuario, todos los días a la hora indicada. Si el equipo estaba apagado, corre al encenderlo. Si MySQL estaba apagado, reintenta cada hora hasta 6 veces.
- **Registro:** cada ejecución queda en `C:\Users\<usuario>\respaldos\respaldo-diario.log`.
- **Probarla:** Programador de tareas → "Diagnostico academico - respaldo diario" → **Ejecutar**, y luego revisa el registro.
- **Conservar solo las últimas copias:** `.\tasks.ps1 schedule-backup -At 02:30 -Keep 30` deja las 30 copias diarias más recientes. Las manuales (`antes-…`) nunca se borran.

### Restaurar un respaldo

1. Detén la API (`Ctrl+C`).
2. En HeidiSQL: *Archivo → Ejecutar archivo SQL* → elige el `.sql`. La base vuelve **exactamente** al estado de esa copia.
3. Ejecuta `.\tasks.ps1 migrate`, por si la copia es de una versión anterior.
4. Arranca la API (`.\tasks.ps1 run`).

## 8. Vaciar la base (demostraciones)

Para mostrar el recorrido completo desde una base vacía:

```powershell
.\tasks.ps1 reset
```

1. Primero se hace un respaldo `antes-vaciar`. **Si el respaldo falla, no se borra nada.**
2. Te pide escribir el nombre de la base (`excel_reader`) para confirmar.
3. Borra todos los datos académicos: matriculados, importaciones, resultados, estudiantes, programas, cursos e inscripciones.
4. **Conserva las cuentas**, para que puedas entrar y empezar por **Importar Excel**.
5. Reinicia la API (`.\tasks.ps1 run`), porque guarda datos en memoria.

Para volver al estado anterior, restaura la copia `…_antes-vaciar.sql`.

`.\tasks.ps1 reset -IncludeUsers` también borra las cuentas; después hay que crear el superadmin con `.\tasks.ps1 bootstrap`.

## 9. Seguridad

- **`core\.env` y `APP_MASTER_KEY`** no van en Git, ni por correo o chat. Entrégalos por un canal privado.
- **Contraseñas:** al menos 12 caracteres. El sistema nunca muestra ni devuelve las contraseñas.
- **Sesiones:** duran 8 horas. Al desactivar una cuenta, sus sesiones se cierran.
- **Pendiente conocido:** "Cerrar sesión" cierra la sesión del navegador, pero el token de la API sigue válido hasta que vence (8 horas). Está planificado en la fase 6, junto con el límite de intentos de login y la limpieza de tokens vencidos.
- **Datos personales:** la base y los respaldos tienen nombres, documentos y correos de estudiantes y, desde matriculados, teléfonos, género, estrato y fecha de nacimiento. Esos datos solo se muestran en el módulo Matriculados (superadmin). Protégelos según las políticas de la institución y no compartas el archivo de matriculados por chat o correo.

## 10. Rutina recomendada

| Cuándo | Qué revisar |
|---|---|
| Cada periodo | Subir primero el archivo de **matriculados** del periodo; luego ESE (que trae el histórico) y el CORHUILA del periodo. Revisar "Sin programa" y pulsar "Recalcular cruce". |
| Cada semana | Que existan las copias `…_diario.sql` de los días con cambios, y el registro `respaldo-diario.log`. |
| Antes de actualizar | `.\tasks.ps1 backup -Label antes-actualizar`, luego `git pull`, `install` y `migrate`. |
| Cuando alguien se va | Desactivar su cuenta en **Seguridad → Usuarios**. Eliminarla para siempre solo si ya no se necesita el registro. |
| Cuando abre o cambia un programa | Asignarlo a su facultad en **Seguridad → Facultades**. |
| Cada semana | Mirar **Sistema → Consumo de servicios** (últimos 7 días): si algún servicio dice "Necesita apoyo", y **Estado del sistema** por si hay avisos. En **Auditoría**, marcar "Solo fallidas" y revisar si hay intentos raros. |

## 11. Sistema: consumo y estado

El módulo **Sistema** es solo del superadmin (permiso `view_system`). Sirve para ver qué tan cargada está la aplicación y qué parte necesita apoyo. Todo es de consulta.

### Consumo de servicios

La API mide cada petición: qué parte del sistema la atendió, cuánto tardó, si falló y qué rol la hizo. Lo guarda por hora y lo conserva 90 días.

- **Rango:** últimas 24 horas, 7, 30 o 90 días. **Actualizar** trae lo último.
- **Recuadros:** peticiones y datos enviados, tiempo medio, porcentaje de errores del servicio y el servicio más lento.
- **Barras:** peticiones por hora (o por día en 30 y 90 días). En rojo, las que fallaron. Pasa el mouse por una barra para ver el detalle.
- **Consumo por servicio:** una fila por parte del sistema (Cursos, Estudiantes, Dashboard…). Dice cuántas peticiones tuvo, su tiempo medio, su **p95** (el tiempo bajo el que queda el 95 % de sus peticiones), el máximo, los errores y los datos enviados.
- **Necesita apoyo:** aparece cuando el p95 pasa de 2 segundos o cuando más del 5 % de sus peticiones falla (errores 5xx). La fila dice el motivo. Importar Excel suele ser lento por naturaleza: revisa sobre todo los servicios de consulta.
- **Rechazos 4xx:** datos inválidos, sin permiso o no encontrado. Son normales y no cuentan como falla.
- Abajo, las **10 rutas más lentas** y las **peticiones por rol**.

### Estado del sistema

Muestra cómo está todo en este momento y se actualiza solo cada 30 segundos.

- **Avisos:** arriba dice "Todo en orden" o lo que conviene revisar: procesador o memoria altos, poco disco, base de datos lenta o sin respuesta, MySQL cerca de su máximo de conexiones, o el correo que no responde (los códigos de contraseña no llegarían).
- **Recuadros:** procesador, memoria y disco del servidor, y el tiempo de respuesta de la base.
- **Detalle:** el proceso de la API (desde cuándo está encendida y cuánta memoria usa), MySQL (versión, conexiones y tamaño), la caché del dashboard (cuántas veces evitó leer la base), el correo y las 10 tablas más grandes.
- **Registro de consumo:** cuántos datos esperan en memoria (se guardan cada minuto), cuándo fue el último guardado y desde cuándo hay datos.

Si alguna vez otro rol necesita ver estas pantallas, se le puede dar el permiso **Ver el sistema** en Seguridad → Roles.

**Al instalar esta versión en otro equipo:** después de traer el código, ejecuta `.\tasks.ps1 install` (descarga la librería `psutil`; sin ella la API no arranca) y `.\tasks.ps1 migrate` (crea la tabla del consumo; sin ella las pantallas de Sistema dan error). Saca antes un respaldo. Los pasos están en el [Manual de instalación](02-manual-de-instalacion.md#10-actualizar-a-una-versión-nueva).

## 12. Auditoría: quién hizo qué

**Sistema → Auditoría** es solo del superadmin (permiso `view_audit`). Muestra quién hizo qué, cuándo, desde qué equipo y qué cambió. Todo es de consulta: nadie puede editar ni borrar el registro desde la aplicación. Se conserva 2 años.

**Qué queda registrado:**

- Los inicios y cierres de sesión, y **los intentos fallidos** con el usuario que se escribió y el motivo (el usuario no existe, contraseña incorrecta, cuenta o rol desactivado).
- Los códigos para cambiar la contraseña (también un correo que no está registrado o un código errado) y cada cambio de contraseña.
- Todo lo que cambia datos: cuentas, roles, permisos, facultades, importaciones de Excel, matriculados y cursos.
- Las consultas **no** se registran. Nunca se guardan contraseñas ni códigos.

**Cómo se usa:**

- **Aviso arriba:** si alguien falló 5 o más veces seguidas (en 15 minutos) con un mismo usuario o desde una misma IP, aparece en naranja. La cuenta **no** se bloquea: si no fue la persona, cámbiale la contraseña.
- **Recuadros:** acciones y fallidas en las últimas 24 horas, la cuenta más activa de la semana y desde cuándo hay registro.
- **Filtros:** desde y hasta, persona, módulo, acción, una búsqueda (usuario, nombre, sobre qué o IP) y "Solo fallidas". El enlace de la página guarda los filtros: se puede copiar y volver a abrir.
- **Tabla:** las fallidas salen en rojo con su motivo. **Ver detalle** muestra qué cambió (antes y después), los datos de la acción y el navegador completo.

**Al instalar esta versión en otro equipo:** ejecuta `.\tasks.ps1 migrate` antes de arrancar; sin la migración nadie puede iniciar sesión. Los pasos están en el [Manual de instalación](02-manual-de-instalacion.md#10-actualizar-a-una-versión-nueva).
