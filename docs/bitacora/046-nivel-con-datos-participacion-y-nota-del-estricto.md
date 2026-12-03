# 046. Nivel con datos en Estudiantes, recuadros de participación, nota del «Estricto» y prueba no presentada

**Fecha:** 3 de diciembre de 2026
**Fase:** Arreglos tras la revisión del usuario
**Rama de código:** `dev` (commits `675703b`, `c024d65`, `1ed2f6d` y `97c6dcf`)

## Por qué

1. **Estudiantes (director de programa).** Con un nivel elegido, al cambiar de año o de periodo la lista se quedaba en ese nivel aunque en el nuevo periodo no tuviera a nadie. El usuario pidió:
   - si el nivel elegido no tiene registros y otro sí, que se muestre uno que tenga;
   - si ningún nivel tiene registros, que diga que ese año y periodo no tienen.
2. **Recuadros de ESE, CORHUILA y Dashboard.** En CORHUILA 2026-2 los recuadros decían 398 presentaciones, pero la lista de abajo traía más filas, porque incluye a los que no presentaron. Los recuadros contaban solo a los que presentaron. El usuario pidió que los recuadros digan cuántos **presentaron**, cuántos estaban **habilitados** y cuántos **faltaron por presentar**, en el módulo y en el Dashboard.
3. **Progreso por programa.** Hacía falta aclarar que el valor «Estricto» es una métrica del sistema: el promedio real, que cuenta con 0 a quienes no presentaron, para incentivar a que todos presenten la prueba.
4. **Estudiantes, Sin resultado.** La columna "Según" decía "Último: 2026-2" aunque se viera 2026-1, y no decía qué prueba faltó. El usuario pidió saber si el estudiante no presentó ESE o CORHUILA.

## Qué cambió

### Estudiantes: nivel con datos (`675703b`)

- `students/js/main.js` guarda `followData` en el estado. Lo activan el cambio de año, el de periodo y "Volver al último periodo".
- Después de cargar, si el nivel elegido tiene 0 en el periodo nuevo y algún otro nivel tiene registros, se pasa al primero con registros (N1 → N4 → Sin resultado) y se vuelve a cargar. Si el nivel elegido tiene registros, se queda.
- Pulsar un nivel con 0 a mano no cambia nada: el salto es solo al cambiar de año o de periodo.
- Si el periodo no tiene a nadie, la lista dice **"El periodo X no tiene registros"**: "Ningún estudiante tiene resultados de ESE o CORHUILA en este periodo. Elige otro año o periodo."
- Funciona igual para todos los roles. Para el decano y el director de programa cuenta solo a sus programas.

### Recuadros de participación (`c024d65`)

Los recuadros "Estudiantes evaluados" y "Presentaciones" se reemplazaron por dos:

| Recuadro | Valor | Nota |
|---|---|---|
| **Presentaron** | Los que tienen resultado (`presentations`) | "de N habilitados (x %)" |
| **Faltaron por presentar** | Los del archivo sin resultado (`not_presented_records`) | "x % de los habilitados" o "Todos presentaron" |

- **Habilitados** = presentaron + faltaron: todas las filas del archivo de la prueba en el periodo. Coincide con las filas de la lista de estudiantes de abajo.
- "Faltaron por presentar" va resaltado en naranja (`.kpi-card-missing` en `shared/style.css`).
- El cálculo vive en `shared/js/participation.js` (nuevo). Lo usan `results-summary.js` (ESE y CORHUILA) y `compare-side.js` (cada mitad del Dashboard). La API no cambió: ya enviaba los dos números.

Ejemplo, 2026-2:

| Prueba | Presentaron | Habilitados | Faltaron |
|---|---|---|---|
| ESE | 184 (95 %) | 194 | 10 (5 %) |
| CORHUILA | 398 (90 %) | 441 | 43 (10 %) |

### Nota del «Estricto» (`1ed2f6d`)

`programs/screen.php` muestra un recuadro **"¿Qué es el promedio «Estricto»?"** en la vista general (debajo del aviso de matriculados) y en el detalle de un programa (antes de la gráfica). Dice que:

- es una métrica de este sistema y no viene en los archivos de ESE ni de CORHUILA;
- es el promedio real del programa, porque cuenta con 0 a los estudiantes que debían presentar (según matriculados) y no lo hicieron;
- muestra cuánto baja el resultado por quienes no presentan, para incentivar que todos presenten la prueba.

Estilo en `programs/style.css` (`.programs-strict-note`).

### Qué prueba no presentó (`97c6dcf`)

- `GET /excel/dashboard/students` trae en cada estudiante sin resultado `missed_tests` (`["ESE M1"]`, `["CORHUILA"]`…) y `missed_period`: las pruebas en las que aparece sin presentar en el periodo elegido o, en el histórico, en su último periodo. Para los que tienen nivel van vacíos.
- En Estudiantes, la columna **Según** de esas filas dice **"No presentó CORHUILA · 2026-2"** o **"No presentó ESE M1 · 2026-1"**, en naranja. Si faltó a dos pruebas del mismo periodo, las une con "ni". "Último: …" queda solo si no hay ese dato.

En los datos reales: en 2026-2, 42 no presentaron CORHUILA y 10 ESE M1; en 2026-1, 23 ESE M1, 28 ESE M2 y 23 ESE M3.

La lista cuenta estudiantes **sin ningún resultado en el periodo**, y los recuadros de CORHUILA cuentan filas del archivo sin resultado. Quien no presentó CORHUILA pero sí ESE M1 en el mismo periodo tiene nivel, y por eso no está en Sin resultado. De ahí que los números puedan diferir un poco (42 frente a 43).

## Verificación

- **Navegador**, con cuentas de prueba:
  - **Estudiantes, director de programa:** con Nivel 4 en 2026-2 (37), al cambiar a 2024 el periodo quedó en 2024-2, donde el Nivel 4 tiene 0, y la lista pasó sola a Nivel 1 (27). El caso "El periodo X no tiene registros" no se pudo ver: con los datos actuales todos los periodos tienen registros.
  - **CORHUILA 2026-2:** "Presentaron 398, de 441 habilitados (90 %)" y "Faltaron por presentar 43, 10 % de los habilitados". La lista de estudiantes dice 441 filas.
  - **ESE 2026-2:** 184 de 194 habilitados (95 %) y 10 faltaron.
  - **Dashboard 2026-2:** las dos mitades con los mismos valores de ESE y CORHUILA.
  - **Progreso por programa:** la nota aparece en la vista general y en el detalle.
- **Pruebas:** 227 pasan. `test_student_levels` comprueba `missed_tests` y `missed_period` en el histórico, en el último periodo y en un estudiante con nivel.
- **Estudiantes, Sin resultado (superadmin):** en 2026-2 la columna dice "No presentó CORHUILA · 2026-2" y "No presentó ESE M1 · 2026-2".
- **Limpieza:** se eliminaron las cuentas de prueba. `deletion_log` suma 3 registros, a nombre de "Limpieza de pruebas (Claude, correcciones 046)" y "(Claude, prueba no presentada)". Tu facultad y tus cuentas no se tocaron.
