# 050. Participación para el decano y el director de programa

**Fecha:** 4 de diciembre de 2026
**Fase:** Pedido del usuario, después de la bitácora 049
**Rama de código:** `dev` (commit `2820732`)

## Por qué

En la [bitácora 049](049-participacion-por-programa.md), **Participación** quedó para el superadmin, el directivo y el director de currículo. El usuario pidió que la vean **todos los roles, cada uno con su alcance**, como ya pasa en Trazabilidad, para que todos tengan la métrica fácil:

| Rol | Qué ve |
|---|---|
| Superadmin, directivo y director de currículo | Todos los programas (igual que antes). |
| Decano | Solo los programas de sus facultades. |
| Director de programa | Solo sus programas. |

También se aprobó que **Participación sea la pantalla de inicio** del decano y del director de programa, en vez de Progreso por programa.

## Qué cambió

### API

- **Migración `0021_scoped_participation`:** da `view_participation` al `decano` y al `director_programa`, si el rol existe y aún no lo tiene. Su `downgrade` quita esas dos asignaciones. El catálogo de roles se actualizó igual.
- **`GET /excel/dashboard/participation`** ya aplicaba el alcance, el mismo de Progreso por programa. Ahora además:
  - trae `scoped` (si la cuenta solo ve sus programas);
  - con alcance, la fila del total se llama **"Total de tus programas"** en vez de "Total institucional";
  - con alcance salen todos los programas de la cuenta, aunque no tengan datos, y nunca "Sin programa" ni los matriculados fuera del catálogo.

### Front

- **Pantalla de inicio:** Dashboard; si la cuenta no lo tiene, **Participación**; si tampoco, Progreso por programa. El decano y el director de programa entran a Participación.
- **Con alcance:** el recuadro dice "Participación de tus programas", el texto de arriba "Tus programas: …" y la tabla termina con "Total de tus programas".
- **Cuenta con alcance pero sin programas:** "Tu cuenta aún no tiene programas asignados", como en Progreso por programa.
- Los estados vacíos ("Falta el archivo de matriculados", "Aún no hay resultados cargados" y el de sin programas) se arman con una sola función, `showEmptyMessage`.

### Pruebas

277 pruebas pasan:

- Nuevas: el total con alcance y sin alcance, y un programa del alcance que no tiene datos.
- Cambiadas: ahora se comprueba que todos los roles que inician sesión tienen el permiso, y la cadena de migraciones incluye `0021` (cinco roles con el permiso; tres después de su `downgrade`).

## Comprobado en el navegador

Copia previa: `excel_reader_2026-12-04_1621_antes-0021.sql`. MySQL quedó en `0021`.

- **Decano** de la Facultad de Ingeniería:
  - entra directo a Participación;
  - ve sus 9 programas (6 con barra, porque los otros 3 no tienen a nadie que debiera presentar en 2026-2);
  - en 2026-2: 215 debían presentar, 203 presentaron, faltan 12, 94,4 %;
  - la tabla cierra con "Total de tus programas" y sin "Sin programa".
- **Director de programa** de Negocios Internacionales: solo su programa, con 78, 72, 6 y 92,3 %, las mismas cifras de esa fila en la vista del directivo.
- **Director de programa sin programas:** "Tu cuenta aún no tiene programas asignados".

**Registros de prueba marcados:**

- Las tres cuentas se llamaron "… (pruebas apoyadas en Claude)" y se borraron al terminar.
- Sus filas de auditoría (75 a 86) llevan la Nota "Prueba hecha con apoyo de Claude (asistente de IA) al revisar: alcance de Participación, paso 049. No es actividad real de una persona.".
- La limpieza firma "Pruebas apoyadas en Claude (alcance de Participación, paso 049)", también en `deletion_log`.
- Las filas 70 a 74 son actividad del usuario y no se tocaron.

## Al actualizar otro equipo

`.\tasks.ps1 migrate`. Los decanos y directores de programa que tengan la sesión abierta deben volver a entrar para ver Participación.
