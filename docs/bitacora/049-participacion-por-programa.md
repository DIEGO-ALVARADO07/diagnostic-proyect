# 049. Participación por programa

**Fecha:** 4 de diciembre de 2026
**Fase:** Pedido del director (después de roles 5b)
**Rama de código:** `dev` (commit `dcf7420`)

## Por qué

El director revisó los módulos y dijo que están bien, pero pidió algo **más gráfico**: ver de una vez, por programa, cuántos estudiantes debían presentar ESE y CORHUILA, cuántos lo hicieron y el porcentaje. Así no tiene que buscar con filtros quién presentó, y el registro que lleva en Excel (hoja "Avance por programa", con meta del 80 % y umbral crítico del 60 %) se hace más rápido.

Se evaluó rehacer otra pantalla:

- **Progreso por programa** ya tiene esas cifras, pero mezcladas con los promedios y el «Estricto». Es demasiado denso para esta pregunta.
- **El Dashboard** quedaría sobrecargado.

Se hizo una **pantalla nueva** que usa los mismos cálculos del Progreso por programa, para que las cifras coincidan en todos los módulos.

Decisiones aprobadas por el usuario:

| Decisión | Valor |
|---|---|
| Dónde | En el menú, justo debajo de Dashboard: **Participación**. |
| Quién la ve | Superadmin, directivo y **director de currículo** (el "director DAVA"). El decano y el director de programa no. |
| Cómo se calcula el % | De los que debían presentar según matriculados del periodo (M1 = semestre 1, M2 = 4, CORHUILA = 5 y 6, M3 = 7), cuántos presentaron. |
| Meta y umbral | Fijos, como en su Excel: "Cumple" desde 80 %, "En riesgo" desde 60 %, "Crítico" por debajo. |
| Periodos que se ofrecen | Solo los que tienen ESE o CORHUILA **y** archivo de matriculados. Los matriculados cambian cada periodo y sin ellos no hay gráfica. Con un solo periodo no hay lista para elegir: se muestra fijo (ajuste pedido por el usuario tras la primera versión). |
| "En qué momento" | El momento de la prueba (M1, M2, M3 y CORHUILA). Los archivos no traen la fecha en que se presentó. |
| Recorrido | Clic en un programa → su Progreso por programa → "Ver sus estudiantes". |

## Qué cambió

### API

**Permiso `view_participation`** (migración `0020_view_participation`)

- Lo tienen el superadmin, el directivo y el director de currículo.
- No crea tablas.

**`GET /excel/dashboard/participation?period=`** (`ParticipationService`)

- Trae un periodo. `periods` solo trae los que tienen ESE o CORHUILA **y** matriculados; por defecto, el más reciente, y si se pide otro (por ejemplo 2026-1, sin matriculados) sale ese. Si hay resultados pero ningún periodo tiene matriculados, `period` viene `null` con `has_results: true`. Para cada programa y para el **total institucional** da:
  - `total`: todas las pruebas con archivo en el periodo, sumadas;
  - `stages`: cada prueba (M1, M2, CORHUILA y M3).
- Cada celda trae:
  - `expected`: debían presentar según matriculados;
  - `presented`: de ellos, cuántos presentaron la prueba en el periodo, en cualquier programa;
  - `missing`: los que faltan;
  - `outside`: presentaron en el programa sin estar en el grupo esperado (otro semestre); no entran en el %;
  - `rate` (%) y `status` (`cumple`, `en_riesgo` o `critico`).
- Casos especiales:
  - **Prueba sin archivo** en el periodo: no viene en `stages` ("a la espera").
  - **Doble programa:** cuenta en ambos programas, también en el total.
- Con alcance (si algún día se le da a un rol con programas), solo salen sus programas.
- `ProgramProgressService` expone ahora sin guion bajo lo que la nueva pantalla reutiliza: `PeriodData`, `period_data`, `enrollment_periods`, `assessment_periods`, `period_program_ids` y `catalog_name`.

### Front

Nueva vista `participation` (`partials/participation/`):

- **Arriba:** el periodo (fijo si solo hay uno con matriculados; lista si hay varios) y unos botones para ver todas las pruebas o solo ESE M1, ESE M2, CORHUILA o ESE M3. Una prueba sin archivo sale gris con "A la espera" o "Sin datos". El enlace guarda el periodo y la prueba (`&test=M1`).
- **Cuatro recuadros:** debían presentar, presentaron (más los que presentaron fuera del grupo), faltan y la participación institucional con su estado.
- **Gráfica principal:** una barra por programa, de mayor a menor %, en verde, amarillo o rojo, con la línea de la meta. Cada barra lleva su % y "X de Y". Clic en la barra: abre el Progreso por programa de ese programa.
- **Tabla "Avance por programa":** debían presentar, presentaron, faltan, % (con barra), estado y el % de cada prueba, más la fila **Total institucional**, como la hoja del director.

- **Sin matriculados en ningún periodo con resultados:** "Falta el archivo de matriculados", con el botón para subirlo a quien tenga `manage_enrollment`.

### Pruebas

- 275 pruebas pasan: 10 nuevas en `test_participation.py`, más los ajustes a la cadena de migraciones, al catálogo de permisos y al conteo de rutas.

## Comprobado en el navegador

- **Directivo:** ve **Participación** debajo de Dashboard.
  - En 2026-2, "Todas": 588 debían presentar, 533 presentaron, 55 faltan, 90,6 %, "Cumple".
  - Con "ESE M1": 148, 138, 10 y 93,2 %. Los 18 programas tienen las mismas cifras de "debían presentar" que Progreso por programa.
  - Clic en una barra abre el progreso del programa, con "Ver sus estudiantes".
- **Decano:** no ve el módulo. Si pide la vista por la URL, se abre Progreso por programa; la API le responde `403`.
- **Ajuste del periodo:** con 2026-2 como único periodo con matriculados, el periodo sale fijo, sin lista. Si se pide `&period=2026-1` por la URL, se abre 2026-2.
- **A 1440 px** la tabla cabe sin barra horizontal; en pantallas angostas los nombres largos ocupan dos líneas.

**Registros de prueba marcados:**

- Las cuentas de prueba se llamaron "Prueba Directivo (pruebas apoyadas en Claude)" y "Prueba Decano (pruebas apoyadas en Claude)" y se borraron al terminar.
- Sus inicios y cierres de sesión y su limpieza quedaron en la auditoría (filas 58 a 65), todas con la Nota "Prueba hecha con apoyo de Claude (asistente de IA) al revisar: módulo Participación, paso 049. No es actividad real de una persona."
- La limpieza firma como "Pruebas apoyadas en Claude (módulo Participación, paso 049)", también en `deletion_log`.
- Para el ajuste del periodo se volvió a crear "Prueba Directivo (pruebas apoyadas en Claude)": filas 66 a 69, con la misma Nota ("…al revisar: periodo de Participación, paso 049…"), y la limpieza firma "Pruebas apoyadas en Claude (periodo de Participación, paso 049)".

**Copia de seguridad:**

- La copia previa a la migración falló: el script se llamó sin `PYTHONPATH`, aunque la migración siguió y quedó aplicada.
- `0020` solo agrega un permiso y tres asignaciones, y su `downgrade` lo deshace.
- Después se tomó `excel_reader_2026-12-04_1549_despues-0020.sql`. La última copia anterior es la de antes de `0019`.

## Al actualizar otro equipo

`.\tasks.ps1 migrate`. Sin `0020` solo el superadmin ve Participación. Las cuentas que ya tenían la sesión abierta deben volver a entrar para que el menú tome el permiso nuevo.

## Pendiente (propuesto, no hecho)

- **Lista con nombre de los que faltan:** hoy Estudiantes solo lista a quien aparece en algún Excel de prueba. Los matriculados que nunca presentaron no salen por nombre.
- **Botón "Descargar reporte (Excel)"** con la tabla, para el registro del director.
- **Asignaturas y Evaluadas** de la hoja del director vienen de otro reporte que el sistema no tiene.
