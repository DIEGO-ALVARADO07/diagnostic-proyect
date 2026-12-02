# 041. Progreso por programa y promedio estricto

**Fecha:** 2 de diciembre de 2026
**Fase:** Roles 3a
**Rama de código:** `dev` (commit `01ecfd9`)

## Por qué

El usuario pidió un módulo de **trazabilidad** para todos los roles (el decano y el director de programa, con su alcance). Tiene dos menús:

- **Progreso por programa.** Es este paso.
- **Por estudiante:** cuánto sacó cada estudiante en cada prueba hasta el semestre que cursa. Es el paso 3b.

También había que definir **quién debía presentar** cada prueba, para el promedio estricto. El usuario explicó:

- El Momento 1 es estrictamente del semestre 1, el Momento 2 del semestre 4 y el Momento 3 del semestre 7.
- CORHUILA es de los semestres 5–6, sobre todo del 5.
- Hay casos raros: alguien con un M3 en el histórico de ESE que en 2026 cursa el semestre 5.

Por eso pidió conservar los rangos de semestre como referencia. El momento es de cada evaluación y se ve en el detalle de cada estudiante.

## La regla, comprobada con los datos

Crucé quién presentó cada prueba con su semestre en matriculados 2026-2, el único periodo con ese archivo. Solo se usaron conteos:

| Prueba | Presentaron | Semestre en matriculados 2026-2 |
|---|---|---|
| ESE M1 2026-2 | 194 | 176 en semestre **1** |
| ESE M2 2026-1 | 177 | 124 hoy en semestre 5, o sea que estaban en **4** |
| ESE M3 2026-1 | 311 | 243 hoy en semestre 8, o sea que estaban en **7** |
| CORHUILA 2026-2 | 441 | 165 en semestre 5 y 272 en semestre 6 |

Con los rangos actuales (M1 = semestres 1–3), "debían presentar M1" serían 724. Con el semestre exacto son 185, casi los mismos 194 que presentaron. El usuario aprobó:

- **Debían presentar:** M1 = semestre 1, M2 = semestre 4, CORHUILA = semestres 5 y 6, M3 = semestre 7, según el archivo de matriculados del mismo periodo.
- **Promedio estricto:** el promedio del archivo repartido entre todos los que debían presentar; los ausentes cuentan 0. Es decir, `promedio × presentaron / (presentaron + ausentes)`.
- **Ausentes:** los esperados que no presentaron esa prueba en el periodo en **ningún** programa, más los que el archivo marca como "no presentó". Quien presentó sin estar en el grupo esperado, como en los casos raros, cuenta como presentado y no se pierde.
- **Sin matriculados del periodo:** no hay estricto; solo el promedio del archivo.

## Qué cambió

### API

| Cambio | Detalle |
|---|---|
| `modules/excel/services/program_progress_service.py` | Etapas `M1`, `M2`, `CORHUILA` y `M3` (el Momento 4 del histórico de 2024 no entra). `stage_cell` calcula una celda. Los esperados salen de los matriculados activos del periodo; el programa se une al catálogo por su nombre normalizado y los que no están en el catálogo se cuentan aparte (`unmatched_enrollment`). La clave de cada persona es el documento con SHA-256, como en matriculados. |
| `GET /excel/dashboard/progress?period=` | Vista general (`view_programs`, con alcance). |
| `GET /excel/dashboard/progress/{program_id}` | Un programa periodo a periodo; `404` fuera del alcance. |
| `scope_program_options` | La función de `dashboard_compare_service` que lista los programas de la cuenta, ahora compartida. |

No hay migraciones.

### Frontend

- **Menú:** nuevo módulo **Trazabilidad** con **Progreso por programa**, que es la vista `programs`. Sale de Manejo estudiantil. El decano y el director de programa siguen entrando ahí.
- **Vista general:** una columna por etapa, con el semestre que debe presentarla. Cada celda muestra promedio, "Estricto" y "X de Y presentaron". "A la espera" quiere decir que no hay archivo; "Sin resultados", que el programa no aparece. Arriba, un aviso dice si el periodo tiene matriculados y cuántos quedan fuera del catálogo.
- **Detalle de un programa:** se abre al pulsar su nombre (`&program=ID`; Atrás del navegador vuelve). Trae una gráfica de líneas por etapa (`programs/js/chart.js`, que corta la línea donde falta un periodo) y la tabla periodo a periodo, con la etiqueta "con matriculados".
- **`data.php`:** recursos `progress` y `progress_history` (`view_programs`).

## Verificación

- **Pruebas:** 209 pasan; antes eran 200. Las nuevas cubren:
  - el estricto con ausentes;
  - quien presentó en otro programa;
  - el periodo sin matriculados;
  - "a la espera" frente a "sin resultados";
  - el alcance y el detalle fuera de alcance;
  - el permiso de las rutas.
- `php -l` y `node --check` sin errores.
- **Datos reales:** 2026-2 tiene matriculados, M1 y CORHUILA; M2 y M3 están a la espera. Ejemplo, Administración Comercial en M1: promedio 142,9, estricto 134,0, 15 de 16 presentaron. 55 matriculados están en programas que aún no están en el catálogo, sobre todo de sedes y modalidades que no salen en ningún archivo.
- **Navegador**, con cuentas de prueba:

  | Rol | Resultado |
  |---|---|
  | Superadmin | 18 programas. El detalle muestra 6 periodos y la gráfica con 3 líneas y CORHUILA como un punto. Atrás vuelve a la lista. |
  | Decano (facultad con 2 programas) | Solo sus 2 programas; pedir el detalle de otro → 404. |
  | Directivo | Ve los 18 programas en el módulo Trazabilidad. |

- **Limpieza:** las cuentas y la facultad de prueba se eliminaron con los servicios. `deletion_log` suma 4 registros, a nombre de "Limpieza de pruebas (Claude, paso 3a)".
