# 037. ESE y CORHUILA con los mismos componentes: filtros, resumen con gráfica y programas

**Fecha:** 30 de noviembre de 2026
**Fase:** 16 (interfaz)
**Rama de código:** `dev` (commit `_(hash)_`)

## Por qué

Los módulos ESE y CORHUILA mostraban lo mismo de formas distintas, porque se hicieron en fases diferentes:

| | ESE | CORHUILA |
|---|---|---|
| Filtros | Año, Periodo, Momento y Asignatura | Periodo, Programa, Semestre y Buscar |
| Gráfica por competencia | No tenía | Sí |
| Programas | Tarjetas de 6 en 6 | Tabla |
| Indicadores | Promedio, programas, estudiantes y presentaciones | Promedio, nivel, estudiantes y presentaciones |

Además, en ESE la Asignatura tenía "Global" y "Todas las asignaturas", que daban el mismo resultado. El usuario pidió una sola vista para las dos pruebas, en la que solo cambien los datos.

## Qué cambió

Solo el frontend. **No hay cambios en la API ni migraciones.** La API ya devolvía a las dos pantallas las métricas por competencia y la lista de programas con sus promedios.

### Tres componentes compartidos (`front/partials/shared/`)

| Componente | Plantilla y JS | Qué muestra |
|---|---|---|
| **Filtros** | `filters-panel.php` y `js/filters-panel.js` | Año → Periodo → Momento y Asignatura, "Restablecer" y el resumen de lo elegido. Cada `fill*` llena un select y devuelve el valor que quedó. |
| **Resumen** | `results-summary.php` y `js/results-summary.js` | Promedio general, nivel promedio, estudiantes evaluados y presentaciones, y la gráfica "Promedio por competencia" con la más baja marcada. |
| **Programas** | `program-cards.php` y `js/program-cards.js` | Tarjetas de 6 en 6 con su paginado. Cada tarjeta muestra el promedio general o el de la asignatura elegida, y al pulsarla abre el detalle del programa. |

Cada pantalla llama a los tres con sus propios datos.

**La Asignatura no pide datos a la API:**
- con **Global**, la gráfica muestra las 4 barras normales y las tarjetas el promedio general;
- con una competencia, su barra queda **resaltada** y las otras tenues (`drawBars`, opción `highlightKey`), y las tarjetas muestran el promedio de esa competencia.

### Módulo ESE

- Orden: **Filtros → Resumen con la gráfica → TD PROGRAMAS** (título y nota) **→ Tarjetas de programas**.
- La Asignatura queda en **Global** o una competencia. Los enlaces viejos con `subject=all` abren en Global. En la vista de estudiante desaparece el modo "todas las asignaturas", pero el panel "Detalle del resultado" sigue mostrando el puntaje de cada una.
- Se quitó el selector **Programa** de arriba a la derecha y su panel "Análisis del programa": la tarjeta ya abre el detalle. El parámetro `program_filter` de la URL ya no se usa.
- El indicador "Programas" pasa a ser "Nivel promedio", como en CORHUILA. El número de programas sigue en el contador del panel ("14 programas").

### Módulo CORHUILA

- Orden: **Filtros → Resumen con la gráfica → Tarjetas de programas → Resultados por estudiante → Sin programa**.
- Se quitó el filtro "Periodo, programa y estudiante" de arriba y la tabla "Promedio por programa".
- **Año y Periodo** solo ofrecen los periodos que tienen archivo de CORHUILA. No hay "Todo el año", porque cada archivo de CORHUILA es de un solo periodo; juntar dos necesitaría cambiar la API.
- **Momento** queda fijo en "Momento único (CORHUILA)" y deshabilitado, porque CORHUILA se aplica una sola vez por periodo. Así no se ofrece un filtro que no cambia nada.
- **Semestre** y **Buscar estudiante** pasaron a la cabecera de la tabla de estudiantes.
  - La búsqueda solo filtra la tabla.
  - El semestre también cambia el resumen y las tarjetas, porque la API calcula las métricas con él. Por eso aparece en la línea del resumen ("Periodo 2026-2 · Semestre 6 · archivo") y en el resumen de filtros.
- El detalle de un programa se abre al pulsar su tarjeta. Allí se ocultan las tarjetas, y el resumen y la gráfica son los del programa. Para volver: "← Todos los programas" o **Atrás** del navegador.
- La Asignatura queda en la URL (`subject`).

### Archivos

| Archivo | Cambio |
|---|---|
| `shared/filters-panel.php`, `shared/js/filters-panel.js` (nuevos) | Componente de filtros. |
| `shared/results-summary.php`, `shared/js/results-summary.js` (nuevos) | Componente de resumen y gráfica. |
| `shared/program-cards.php`, `shared/js/program-cards.js` (nuevos) | Componente de programas, con `metricForSubject` y `metricLabelForSubject`. |
| `shared/js/charts/bars.js` | Opción `highlightKey`: resalta una barra y deja tenues las demás. |
| `shared/js/charts/bubbles.js` | La tarjeta "Sin programa" lleva la clase `is-sin-programa`. |
| `shared/style.css` | Estilos del resumen, de las barras tenues, del select deshabilitado y de la tarjeta "Sin programa". Gráfica de 360 px mínimo en móvil. Se quitaron los estilos del selector y del panel de programa de ESE. |
| `ese/screen.php` y `ese/js/*` | Usa los tres componentes. Sin el selector de programa ni "Todas las asignaturas". |
| `corhuila/screen.php`, `corhuila/js/main.js` y `corhuila/style.css` | Usa los tres componentes. Semestre y búsqueda en la tabla de estudiantes. |
| `index.php` | La vista `corhuila` ya no carga `dashboard/style.css`. |

El **Dashboard** (ESE frente a CORHUILA) no cambia: sigue usando `compare-side.php`.

## Verificación

- `php -l`, `node --check` y una revisión de que cada `import` apunta a una función exportada: sin errores.
- Pruebas del backend: 167 OK. No cambió el backend.
- **En el navegador**, con la base local y la sesión del usuario, a 1440 px y a 375 px (móvil):

  | Pantalla | Comprobación | Resultado |
  |---|---|---|
  | ESE | Orden Filtros → Resumen → TD PROGRAMAS → Tarjetas | Correcto |
  | ESE | Asignatura Inglés | 3 barras tenues y 1 resaltada; las tarjetas dicen "Inglés" |
  | ESE | 2024 → 2024-2 → Momento 2 | Cambian el promedio, las presentaciones y la gráfica; la asignatura se conserva |
  | ESE | Página 2 de programas, Restablecer, abrir programa y estudiante | Correcto |
  | ESE | Enlace viejo con `subject=all` | Abre en Global |
  | CORHUILA | Momento | "Momento único (CORHUILA)", deshabilitado |
  | CORHUILA | Asignatura, paginado de tarjetas, entrar y salir de un programa (botón y Atrás) | Correcto |
  | CORHUILA | Semestre 6 | 272 filas en la tabla; el resumen pasa a 243 presentaciones y lo indica |
  | CORHUILA | Búsqueda "sistemas" | Solo cambia la tabla |
  | Dashboard | Sin cambios | Correcto |
  | Móvil | Ancho de página | Sin desplazamiento horizontal |

- Solo hay un periodo con archivo de CORHUILA (2026-2), así que el cambio de año y de periodo en CORHUILA se revisó en el código, no con datos reales.
