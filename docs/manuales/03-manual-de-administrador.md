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
| **director de currículo** (antes *instructor*) | Importar ESE y CORHUILA; consultar el Dashboard, ESE y CORHUILA; asignar el programa a los "Sin programa"; ver estudiantes por nivel; crear cursos, agregarles estudiantes y eliminarlos (de forma lógica). Solo cambió el nombre del rol. |
| **directivo** (rector, vicerrector…) | Solo lectura de todos los módulos menos los de administración. Su menú llega en la próxima versión; por ahora ve su perfil. |
| **decano** | Solo lectura de Programas y Estudiantes de los programas de **sus facultades** (puede tener varias). Por ahora ve su perfil. |
| **director de programa** | Solo lectura de Programas y Estudiantes de **sus programas** (puede tener varios). Por ahora ve su perfil. |
| **estudiante** | Rol "invitado": no inicia sesión. Solo sirve para marcar los registros de estudiantes. |

Los roles y sus permisos están guardados en la base. El superadmin tiene siempre todos los permisos; los demás, los que su rol tenga asignados. La lista completa de permisos está en [Seguridad y migraciones](../06-seguridad-y-migraciones.md#roles).

**Menú del superadmin:** **Matriculados**, Dashboard, ESE, CORHUILA, Importar Excel, Estudiantes, Cursos, **Cursos eliminados**, **Importaciones**, **Usuarios**, **Crear cuenta** y Mi perfil.

Matriculados va primero en el menú porque sin ese archivo los resultados de CORHUILA no tienen programa. Al entrar se abre el Dashboard.

**Principio de auditoría:** eliminar es **en dos pasos**.

1. **Desactivar:** el registro deja de usarse, pero se conserva con **quién y cuándo**.
2. En la lista de desactivados, solo el superadmin puede **reactivarlo** o **eliminarlo para siempre**. La eliminación permanente pide confirmación y deja constancia en el registro de eliminaciones (qué, quién y cuándo).

Vale para cuentas, roles, permisos y facultades. Importaciones y cursos siguen con desactivar y restaurar.

## 2. Cuentas de usuario

### Crear una cuenta

**Crear cuenta** → nombre completo, nombre de usuario, correo, **rol** (Directivo o Director de currículo) y **contraseña inicial** (al menos 12 caracteres) → **Crear cuenta**.

Las cuentas de **decano** y **director de programa** necesitan sus facultades o programas; la pantalla para vincularlos llega con la administración de facultades. Mientras tanto se crean con `POST /users` (`faculty_ids` para el decano, `program_ids` para el director).

- Entrega la contraseña inicial a la persona por un canal privado y pídele que la cambie en **Mi perfil**.
- No se pueden crear otros superadmin desde la pantalla. El primero se crea al instalar, con `tasks.ps1 bootstrap`.

### Términos de uso: quién crea las cuentas

- Solo el **superadmin** crea cuentas. No hay registro público.
- Cada cuenta se crea con el **respaldo y la autorización** de la institución (por ejemplo, la solicitud de la dependencia o el nombramiento de la persona). El superadmin conserva ese soporte.
- El rol y el alcance (facultades o programas) deben ser los que la autorización indica. Si la persona cambia de cargo, se ajustan; si deja la institución, se desactiva la cuenta.
- La contraseña es personal. Quien recibe la cuenta acepta usarla solo para sus funciones y no compartir los datos de estudiantes que consulte.

### Ver y desactivar cuentas

**Usuarios** muestra las cuentas activas, con búsqueda y filtro por rol.

**Desactivar** pide confirmación. La persona pierde el acceso y sus sesiones se cierran. La cuenta se conserva.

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
| `.\tasks.ps1 test` | Comprobar que todo funciona: 167 pruebas, sin tocar la base real. |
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
| Cuando alguien se va | Desactivar su cuenta en **Usuarios**. |
