# 051. Quiénes no presentaron, y filtros por prueba y estado

**Fecha:** 4 de diciembre de 2026
**Fase:** Pedido del usuario, después de la bitácora 050
**Rama de código:** `dev` (commit `2820732`)

## Por qué

El usuario pidió dos cosas para que la lectura sea más fácil:

1. **Participación:** que "Faltan" diga cuántos son de **ESE** y cuántos de **CORHUILA**, y poder ver **quiénes** no presentaron cada una.
2. **Trazabilidad → Por estudiante:** poder filtrar por **prueba** (M1, M2, CORHUILA o M3) y por si **presentó o no**.

La propuesta se aprobó tal cual.

## Qué cambió

### API

**`GET /excel/dashboard/participation`**

- Cada fila (y el total) trae `ese`: los momentos 1, 2 y 3 con archivo en el periodo, sumados.
- Así "faltan" se separa en `ese.missing` y `stages.CORHUILA.missing`.

**`GET /excel/dashboard/participation/missing?period=&test=&program_id=&search=&page=&page_size=`** (nuevo, `view_participation`)

- Quiénes **debían presentar y no lo hicieron**, sacados del archivo de **matriculados** del periodo. Por eso salen también los que nunca han presentado nada.
- Una fila por estudiante y programa, con:
  - nombre, tipo y número de documento, programa y semestre;
  - las pruebas que le faltan;
  - `in_trace`: si aparece en algún archivo de ESE o CORHUILA.
- **No se muestran** teléfonos, correos ni los demás datos de matriculados.
- Filtros:
  - `test`: `all`, `ESE`, `M1`, `M2`, `CORHUILA` o `M3`;
  - `program_id`;
  - `search`: nombre o documento, 3 letras o más.
- Va de 25 en 25. `ese` y `corhuila` cuentan las pruebas que faltan (con el programa elegido, sin la búsqueda), y `programs` trae los programas con alguien que falta.
- Se calcula igual que el % de Participación: falta quien debía presentar y no presentó esa prueba en el periodo en ningún programa.
- Con alcance, solo sus programas; un programa ajeno da `404`.

**`GET /excel/dashboard/trace/students`**

- Gana `stage` (`M1`, `M2`, `CORHUILA` o `M3`) y `status`, con el mismo estado de las columnas:
  - `presented`: presentó;
  - `not_presented`: no presentó o sin registro;
  - `pending`: le toca ahora o más adelante.
- `stage` sin `status` no filtra, y `status` sin `stage` vale para cualquier prueba.
- La regla del estado quedó en una sola función (`status_of`), que usan la lista, el filtro y el detalle.

### Front

**Participación**

- **Botones de prueba:** se agregó **ESE** (los tres momentos juntos). Quedan Todas · ESE · ESE M1 · ESE M2 · CORHUILA · ESE M3.
- **Recuadro "Faltan":** con "Todas", debajo dice por ejemplo "ESE 10 · CORHUILA 45".
- **Columna "Faltan" de la tabla:** también separada, en **una sola línea**: etiquetas pequeñas "ESE 1" (azul claro) y "CORH 2" (ámbar claro) y, a la derecha, el número. Las pruebas en 0 no salen. El detalle completo va en el texto al pasar el mouse. El número es un botón que baja a la lista con ese programa elegido.
  - Ajuste pedido por el usuario: la primera versión ponía "ESE 1 · CORHUILA 2" en una segunda línea, ceros incluidos, y se veía cargada.
- **Nueva sección "Estudiantes que no presentaron":**
  - usa la prueba elegida arriba, un selector de programa (que va en la URL como `missing_program`) y una búsqueda por nombre o documento;
  - muestra una tabla de 25 en 25 con quién, documento, programa, semestre y qué le falta;
  - si el estudiante está en algún archivo, su nombre abre Por estudiante con su documento ya buscado.

**Trazabilidad → Por estudiante**

- Dos filtros nuevos:
  - **Prueba:** cualquiera, ESE M1, ESE M2, CORHUILA o ESE M3.
  - **Estado:** cualquiera, presentó, no presentó o todavía no le toca.
- Los dos van en la URL (`stage`, `status`).
- Si se elige una prueba sin estado, un aviso pide elegir el estado.
- Con "No presentó", una nota explica:
  - qué cuenta como "no presentó";
  - que aquí solo están los estudiantes de algún archivo;
  - y, a quien puede ver Participación, que los matriculados que nunca presentaron nada están en su lista.

### Pruebas

283 pruebas pasan:

- La suma de ESE.
- La lista de quienes faltan: todas las pruebas, cada filtro, páginas, alcance y sin matriculados.
- El filtro por prueba y estado.
- La ruta nueva, con su permiso.

## Comprobado en el navegador (2026-2)

**Directivo, en Participación**

- **Todas:** "Faltan 55", que son ESE 10 y CORHUILA 45. La lista trae los mismos 55 estudiantes, de 25 en 25, y 22 de los primeros 25 tienen enlace a Por estudiante.
- **CORHUILA:** 45. Desde "Faltan" de Ingeniería de Sistemas, la lista se filtra a ese programa (1 estudiante) y la URL lo guarda.
- El nombre del estudiante abre Por estudiante con su documento: 1 resultado.

**Directivo, en Por estudiante**

- 3.243 estudiantes en total.
- CORHUILA + "Presentó": 398.
- CORHUILA + "No presentó": 1.892, con la nota.

Esta última cifra es alta porque "no presentó" incluye "sin registro": estudiantes del histórico ya pasados del semestre 6 (o sin matriculados que digan su semestre) que no tienen CORHUILA, que solo existe desde 2026. Con el filtro de **periodo** se acota.

**Decano de Ingeniería**

- "Faltan 12", con ESE 4 y CORHUILA 8.
- La lista solo ofrece programas de Ingeniería.
- Otro programa por la URL de datos da `404`.

**Registros de prueba marcados:**

- Las cuentas "Prueba Directivo / Prueba Decano (pruebas apoyadas en Claude)" se borraron al terminar.
- Sus filas de auditoría (91 a 98) llevan la Nota "Prueba hecha con apoyo de Claude (asistente de IA) al revisar: faltantes y filtros, paso 051. No es actividad real de una persona.".
- La limpieza firma "Pruebas apoyadas en Claude (faltantes y filtros, paso 051)".
- Las filas 87 a 90 son del usuario y no se tocaron.
- Para revisar el ajuste del diseño se volvió a crear "Prueba Directivo (pruebas apoyadas en Claude)": filas 99 a 102, con la misma Nota ("…al revisar: diseño de Faltan, paso 051…").
- A 1440 px la tabla sigue cabiendo sin barra horizontal.

## Ajuste: "Sin pruebas en el sistema" (commit `b3a3fe7`)

**Qué pasó.** El usuario vio en la lista de quienes no presentaron a un estudiante con el nombre en letra oscura, sin enlace. Al buscarlo en Por estudiante, no salía.

**Lo que se revisó**, solo leyendo la base:

- El estudiante está en matriculados 2026-2, en semestre 6, así que debía presentar CORHUILA.
- No aparece en ningún archivo de ESE ni de CORHUILA, ni por documento, ni por nombre, ni por correo.
- Los dos nombres parecidos que salieron eran de otros programas.

**Por qué se ve así.** Funcionaba como estaba diseñado: la lista de quienes faltan sale de matriculados, y Por estudiante solo tiene a quienes están en algún archivo. O no presentó, o su fila no vino en el archivo de CORHUILA cargado; el sistema no puede distinguir entre las dos.

**Qué cambió** para que se entienda sin leer la nota al pie:

- **Participación → Estudiantes que no presentaron:**
  - Quien no está en ningún archivo lleva la etiqueta gris punteada **"Sin pruebas en el sistema"**. Al pasar el mouse, explica que está en matriculados pero no en los archivos (no ha presentado nada, o su fila no vino en el archivo cargado) y que por eso no sale en Por estudiante.
  - La nota al pie también lo explica.
  - El documento ya no se parte en dos líneas.
- **Por estudiante:** cuando no hay resultados, la tabla vacía (encabezados y flechas) **se esconde** y en su lugar sale un aviso centrado que se nota:
  - un icono de búsqueda en un círculo ámbar;
  - el título "No encontramos a «lo que buscaste» en Por estudiante" (o "…estudiantes con esos filtros" si no se buscó a nadie);
  - un recuadro ámbar **"¿Por qué puede pasar?"**, que explica que la lista solo tiene a los estudiantes de algún archivo;
  - los botones **"Buscarlo en Participación →"** y **"Ver todos"**.
  - Ajuste pedido por el usuario: la primera versión era un párrafo pequeño debajo de la tabla vacía y no se notaba.
- **"Buscarlo en Participación"** abre `participation&missing_search=…`, con la búsqueda ya escrita en la lista de quienes no presentaron y la página bajada hasta ella.

**Comprobado en el navegador (directivo):**

- Con CORHUILA, en la primera página: 24 nombres con enlace y 1 con la etiqueta.
- Buscar por documento a ese estudiante en Por estudiante muestra el aviso centrado. "Buscarlo en Participación" lleva a la lista con un solo resultado, él, con la etiqueta.
- "Ver todos" quita la búsqueda y vuelve la tabla (3.243 estudiantes).
- Para esto se volvió a crear la cuenta de prueba; sus filas 107 a 110 llevan la Nota ("…al revisar: aviso de búsqueda sin resultados, paso 051…").
- La cuenta de prueba "Prueba Directivo (pruebas apoyadas en Claude)" se borró. Sus filas 103 a 106 llevan la Nota ("…al revisar: aviso Sin pruebas en el sistema, paso 051…").

## Al actualizar otro equipo

No hay migración nueva. Basta traer el código; la API se recarga sola en desarrollo o se reinicia en el servidor.
