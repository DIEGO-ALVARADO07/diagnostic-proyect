# 044. "A la espera" frente a "Sin datos", y Por estudiante como tabla

**Fecha:** 3 de diciembre de 2026
**Fase:** Ajustes de trazabilidad, tras la revisión del usuario
**Rama de código:** `dev` (commit `bb03f93`)

## Por qué

El usuario hizo dos observaciones al revisar Trazabilidad:

1. Preguntó por qué decía **"A la espera"** en periodos como 2024, donde no hubo registros o no se cargaron. "A la espera" daba a entender que faltaba un archivo, también para pruebas que nunca existieron en ese periodo (CORHUILA antes de 2026).
2. Pidió que **Por estudiante** liste a los estudiantes de la misma manera que Progreso por programa, con **botones a los lados** para pasar entre registros sin saturar la pantalla. Antes había que buscarlos y salían hasta 50. Se confirmó con el usuario que se refería a esto y no a flechas en el detalle ni en Estudiantes.

## Qué cambió

### "A la espera" solo donde todavía se puede cargar

- La regla es la misma de Importar Excel: solo se cargan el periodo actual y el anterior (`periodosDeCarga()`). Si a una prueba le falta el archivo:
  - en esos periodos dice **"A la espera"**;
  - en los anteriores, **"Sin datos"**.
- Se aplica en **Progreso por programa** (vista general, detalle por programa y la línea de contexto) y en las dos mitades del **Dashboard** ("A la espera del archivo" frente a "Sin datos en este periodo").
- Las pantallas reciben esos periodos en `data-waiting-periods`. En el Dashboard es aparte de `data-upload-periods`, que sigue vacío para quien no puede cargar.

Ejemplo, Administración Comercial con la fecha de hoy (diciembre de 2026, se puede cargar 2026-2 y 2026-1):

| Periodo | M1 | M2 | CORHUILA | M3 |
|---|---|---|---|---|
| 2026-2 | 142,9 | A la espera | 253,5 | A la espera |
| 2026-1 | 142,8 | 146,3 | A la espera | 161,7 |
| 2025-2 | 141,7 | 147,5 | Sin datos | 156,1 |
| 2024-1 | Sin datos | Sin datos | Sin datos | 128,3 |

### Por estudiante como tabla

**API:** `GET /excel/dashboard/trace/students`

- Ahora devuelve **todos** los estudiantes por páginas (`page`, `page_size` 25, hasta 50), en orden alfabético. Ya no hay tope de 50 ni `truncated`.
- Cada fila trae el semestre actual (matriculados) y las **4 etapas** con el mismo cálculo del detalle: los matriculados se buscan en una sola consulta para toda la página.
- La búsqueda con menos de 3 letras no filtra.
- La respuesta trae los programas para el filtro (con alcance, solo los de la cuenta).

**Pantalla:**

- Una fila por estudiante: nombre y documento, programa, semestre actual y una columna por etapa. Si la presentó, su promedio y periodo; si no, su estado con color: "No presentó", "Sin registro", "Le toca ahora" o "Más adelante".
- **Flechas ‹ › a los lados** de la tabla: pasan de página y acompañan al bajar por la lista (`position: sticky`). En la primera y la última página la flecha correspondiente se apaga.
- Arriba, "Página X de Y · desde–hasta de total".
- Filtros: búsqueda y **Programa**; "Ver todos" los quita. La página, la búsqueda y el programa quedan en la URL.
- El detalle no cambia; su botón ahora dice "← Volver a la lista".

### Lo más reciente primero, y filtro por año y periodo

El usuario pidió después, para todos los roles, poder ver primero los registros más recientes (2026-2 y 2026-1) e ir bajando por años, y filtrar por año o periodo.

- **Orden:** por el periodo de la última prueba de cada estudiante, del más reciente al más antiguo, y por nombre dentro de cada periodo. Un estudiante cuya única prueba es de 2024 queda al final aunque su nombre empiece por A.
- **Filtros Año → Periodo:** con un año (`year=2025`) o un periodo (`period=2025-1`) quedan los que tienen alguna prueba en él. El periodo solo se habilita con un año elegido. La respuesta trae `periods` para llenarlos.
- Los filtros ahora son cuatro (Buscar, Programa, Año y Periodo). En ventanas de menos de 1100 px pasan a dos filas.
- **Corrección:** el filtro de programa tenía el mismo atributo (`data-trace-program`) que el dato "Programa" del detalle, y el detalle escribía en el filtro. El filtro pasó a `data-trace-program-filter`.

Con los datos reales: al entrar salen primero los de 2026-2. "2025" deja 1476 estudiantes y "2025-1", 817, de 25 en 25. "Ver todos" vuelve a 3243.

## Verificación

- **Pruebas:** 218 pasan. Hay una nueva sobre el orden: lo más reciente va primero, aunque otro nombre vaya antes alfabéticamente. La de búsqueda se reemplazó por dos:
  - la lista paginada con etapas, páginas, búsqueda, programa, año y periodo;
  - el alcance en la lista y en el detalle.
- `php -l` y `node --check` sin errores.
- **Datos reales:** 3243 estudiantes en 130 páginas. La lista responde en unos 20 ms con la caché cargada.
- **Navegador**, con cuentas de prueba:
  - La flecha › pasa a "Página 2 de 130 · 26–50 de 3.243" y se habilita ‹.
  - Filtrar por Administración Comercial da 107 en 5 páginas, y con "garcia", 2.
  - "Ver todos" vuelve a 3243.
  - El decano ve 204, con solo sus 2 programas en el filtro.
  - El detalle de Administración Comercial muestra "A la espera" en 2026-2 y 2026-1, y "Sin datos" de 2025-2 hacia atrás.
- **Limpieza:** las cuentas y la facultad de prueba se eliminaron con los servicios. `deletion_log` suma 3 registros, a nombre de "Limpieza de pruebas (Claude, ajustes de trazabilidad)". Para el filtro por año, como ya existe una facultad real, la prueba se hizo con un superadmin y un director de programa, sin tocar facultades; suma 2 registros más ("Limpieza de pruebas (Claude, filtro por periodo)").
