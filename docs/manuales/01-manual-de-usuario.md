# Manual de usuario

**Sistema:** Diagnóstico académico — comparación ESE + CORHUILA
**Para:** directores de currículo, antes instructores (y superadmin en su uso diario)
**Versión:** 2 de diciembre de 2026

---

## 1. ¿Para qué sirve el sistema?

El sistema reúne los resultados de dos pruebas de los estudiantes y los convierte en información para decidir cursos de refuerzo:

| Prueba | Qué es | Cómo llega |
|---|---|---|
| **ESE** | Simulacros por momentos de la carrera. | Un Excel con **todo el histórico** (hojas `BD GEN` y `TD PROGRAMAS`). |
| **CORHUILA** | Prueba institucional de un periodo. | Un Excel **por periodo** (hoja `Calificaciones` exportada de Moodle). |

Con esos archivos puedes:

- **comparar** ESE y CORHUILA en el mismo periodo, por programa y por competencia;
- ver a **cada estudiante en un nivel** (N1 a N4) y encontrar quiénes necesitan refuerzo;
- **crear cursos** por nivel y materia, y agregarles de una vez a los estudiantes que tienen ese nivel.

Los estudiantes **no se crean a mano**: aparecen solos al subir los Excel.

El administrador sube además, en cada periodo, el **archivo de matriculados** de la institución. De ahí salen el **programa**, el **documento** y el **semestre** de los estudiantes de CORHUILA, que el Excel de Moodle no trae.

## 2. Conceptos básicos

**Periodo.** El año se divide en dos periodos: `AAAA-1` (primer semestre) y `AAAA-2` (segundo semestre). Ejemplo: `2026-2`.

**Momento (solo ESE).** ESE se aplica en momentos de la carrera:

| Momento | Semestres que mide |
|---|---|
| Momento 1 | 1 a 3 |
| Momento 2 | 4 a 6 |
| Momento 3 | 7 en adelante |
| Momento 4 | 8 a 10 (solo en el histórico de 2024) |

CORHUILA tiene un único momento (semestres 5 y 6).

**Competencias (materias).** Se comparan las **4 comunes** a las dos pruebas: Lectura crítica, Competencias ciudadanas, Razonamiento cuantitativo e Inglés.

**Niveles.** Cada puntaje de competencia (0 a 300) se ubica en una escala común:

| Nivel | Puntaje | Inglés |
|---|---|---|
| Nivel 1 | 0 a 125 | A1 |
| Nivel 2 | 126 a 156 | A2 |
| Nivel 3 | 157 a 198 | B1 |
| Nivel 4 | 199 a 300 | B2 |

**Nivel general de un estudiante.** Es el promedio de sus niveles en las 4 competencias, **redondeado hacia abajo**. Ejemplo: niveles 2, 3, 2 y 3 dan 2,5, así que queda en **Nivel 2**. "Sin resultado" quiere decir que no presentó o no tiene puntajes.

## 3. Entrar y salir

1. Abre la dirección que te dio el administrador (por ejemplo, `http://127.0.0.1:8081/front/login.php`).
2. Escribe tu **usuario** y tu **contraseña**, y pulsa **Entrar**.
3. Para salir, pulsa **Cerrar sesión**, abajo en el menú de la izquierda. Si el menú es largo, desplázalo con la rueda del mouse; "Cerrar sesión" siempre queda visible abajo.

La sesión dura 8 horas. Si vence, el sistema te devuelve a la pantalla de ingreso.

**Menú del director de currículo:** Dashboard; Participación; **Manejo estudiantil** (ESE, CORHUILA, Importar Excel, Estudiantes y Cursos); y Mi perfil. Son las mismas pantallas que tenía el instructor: el rol solo cambió de nombre.

Las pantallas están agrupadas en **módulos**. Pulsa **Manejo estudiantil** para desplegar sus opciones; el módulo de la pantalla abierta aparece desplegado.

**Menú del directivo:** Dashboard; Participación; **Manejo estudiantil** (ESE, CORHUILA, Estudiantes y Cursos); **Trazabilidad** (Progreso por programa y Por estudiante); **Histórico** (Importaciones); y Mi perfil. Todo de solo lectura. Puede usar todos los filtros, pero no crea, sube, asigna ni elimina nada.

**Menú del decano y del director de programa:** Participación, **Manejo estudiantil** (Estudiantes), **Trazabilidad** (Progreso por programa y Por estudiante) y Mi perfil, todo con solo sus programas. Al entrar se abre Participación. Solo aparecen los programas de su facultad o los suyos.

Con **Histórico → Importaciones** el director de currículo y el directivo consultan los archivos cargados y cuál está activo. Solo el administrador desactiva o restaura.

En el celular o en una ventana angosta, el menú se abre con el botón **☰** de arriba.

## 4. Importar Excel

Úsalo cada vez que llegue un archivo nuevo.

1. Entra a **Importar Excel**.
2. **Prueba:** elige **ESE** o **CORHUILA**.
3. **Periodo de la carga:** solo aparecen el periodo **actual** y el **anterior**, para no mezclar archivos de otros años.
4. **Archivo de Excel:** `.xlsx`, `.xlsm`, `.xls` u `.ods`, de hasta 30 MB.
5. Pulsa **Importar resultados** y espera; el botón dice "Procesando archivo…".

Qué tener en cuenta:

- **ESE** debe tener las hojas `BD GEN` y `TD PROGRAMAS`. Trae todo el histórico, así que cada carga nueva reemplaza a la anterior, que queda guardada como histórica.
- **CORHUILA** es la hoja `Calificaciones` de Moodle. Cada periodo tiene su propio archivo.
- **Si subes el mismo archivo dos veces**, no se duplica.
- **Si el sistema dice que el archivo está desactivado**, pídele al administrador que lo restaure; no sirve subirlo de nuevo.

## 5. Dashboard (inicio)

Muestra **ESE a la izquierda y CORHUILA a la derecha**, en el mismo periodo.

**Filtros:**

| Filtro | Qué hace |
|---|---|
| Año | Al elegirlo, se pone solo el periodo más reciente de ese año. |
| Periodo | Periodo 1 o 2 del año elegido. |
| Momento (solo ESE) | Solo ofrece los momentos que existen en ese periodo. |
| Programa | Filtra las dos pruebas por programa, incluido "Sin programa". |

**Volver al último periodo** regresa al periodo más reciente. Al entrar, siempre se ve el último periodo cargado.

**Cada mitad** muestra:
- el promedio, el nivel promedio, cuántos **presentaron** (de cuántos estaban habilitados) y cuántos **faltaron por presentar**;
- las barras de las 4 competencias, con la más baja marcada;
- la tabla de programas.

**Si una prueba no tiene archivo en ese periodo**, su mitad dice **"A la espera del archivo"** cuando el periodo todavía se puede cargar (el actual o el anterior) y, si tienes permiso, ofrece el botón para subirlo. En periodos más viejos dice **"Sin datos en este periodo"**: ese archivo nunca se cargó, por ejemplo CORHUILA antes de 2026.

**Abajo** aparecen el **programa más bajo** de cada prueba, el de ESE y el de CORHUILA lado a lado, con su nivel y su promedio, y la **competencia más baja en común**, también en dos columnas: su promedio en ESE, en CORHUILA y el de las dos. Si el programa más bajo de ESE no presentó CORHUILA, igual ves cuál es el más bajo de CORHUILA.

**Ver módulo** abre ESE o CORHUILA con los mismos filtros que tenías. Ejemplo: si estabas en 2026 · Periodo 1 · Momento 2, ESE abre así.

### Participación por programa

**Participación** (debajo de Dashboard; la ven todos los roles: el superadmin, el directivo y el director de currículo con todos los programas, el decano con los de sus facultades y el director de programa con los suyos; para ellos dos es la pantalla de inicio y el total se llama "Total de tus programas") responde de una vez: **por programa, cuántos estudiantes debían presentar la prueba, cuántos la presentaron, cuántos faltan y el porcentaje**.

- **Periodo y prueba:** solo aparecen los periodos que tienen archivo de **matriculados**, porque cambian cada periodo y sin ellos no hay gráfica. Si hay uno solo, se muestra fijo; cuando haya más, podrás elegirlo. Arriba también eliges si ves **todas las pruebas** juntas o solo **ESE M1, ESE M2, CORHUILA o ESE M3**. Una prueba sin archivo en ese periodo sale en gris con "A la espera" o "Sin datos".
- **Recuadros:** debían presentar, presentaron, faltan y la participación de toda la institución.
- **Gráfica:** una barra por programa, de mayor a menor. **Verde** = Cumple (80 % o más), **amarillo** = En riesgo (60 a 79 %), **rojo** = Crítico (menos de 60 %). La línea punteada es la meta del 80 %. Al lado de cada barra ves el % y "X de Y".
- **Tabla:** las mismas cifras con el estado, el % de cada prueba y el **Total institucional** al final.
- **Para ir al detalle:** pulsa un programa (en la gráfica o en la tabla). Se abre su Progreso por programa y, desde ahí, **Ver sus estudiantes**.
- **Cuántos faltan de cada prueba:** con "Todas", el recuadro **Faltan** y la columna *Faltan* dicen cuántos son de ESE y cuántos de CORHUILA: en el recuadro "ESE 10 · CORHUILA 45" y en la tabla unas etiquetas pequeñas ("ESE 1", "CORH 2") junto al número; la prueba en la que no falta nadie no sale. El botón **ESE** junta los tres momentos.
- **Quiénes faltan:** abajo, **Estudiantes que no presentaron** muestra uno por uno, de 25 en 25, a los que debían presentar la prueba elegida arriba y no lo hicieron, con su documento, programa, semestre y qué le falta.
  - Puedes elegir un programa o buscar por nombre o documento.
  - Pulsar el número de *Faltan* de un programa en la tabla te lleva a la lista con ese programa.
  - Salen también los que nunca han presentado nada, porque la lista sale de matriculados.
  - Si el estudiante ya está en algún archivo, su nombre abre su detalle en Por estudiante. Si no, lleva la etiqueta **"Sin pruebas en el sistema"**: está matriculado, pero no aparece en ningún archivo de ESE ni de CORHUILA (no ha presentado nada, o su fila no vino en el archivo cargado), y por eso no lo encontrarás en Por estudiante.

**De dónde salen las cifras:** "debían presentar" sale del archivo de **matriculados** del periodo (M1 = semestre 1, M2 = semestre 4, CORHUILA = semestres 5 y 6, M3 = semestre 7). Quien presentó sin estar en ese semestre se cuenta aparte y no entra en el %. Quien está en dos programas cuenta en ambos. Si ningún periodo con resultados tiene matriculados, la pantalla dice "Falta el archivo de matriculados".

### Progreso por programa

**Trazabilidad → Progreso por programa** muestra cada programa en las cuatro pruebas de la carrera, en el periodo elegido:

| Columna | Quiénes deben presentarla |
|---|---|
| M1 (ESE · Momento 1) | Semestre 1 |
| M2 (ESE · Momento 2) | Semestre 4 |
| CORHUILA | Semestres 5 y 6 |
| M3 (ESE · Momento 3) | Semestre 7 |

Cada celda trae:

- **Promedio:** el del archivo, de los que presentaron (el mismo del Dashboard).
- **Estricto:** los que debían presentar y no lo hicieron cuentan 0. Ejemplo: si 15 presentaron con 142,9 y faltó 1 de los que debían, el estricto es 142,9 × 15 / 16 = 134,0.
- **Presentaron X de Y:** Y son los que debían presentar.

El recuadro **"¿Qué es el promedio «Estricto»?"** lo recuerda en la pantalla: es una métrica de este sistema, no viene en los archivos de ESE ni de CORHUILA, y es el promedio real del programa. Muestra cuánto baja el resultado por quienes no presentan, para incentivar que todos presenten la prueba.

Quién "debía presentar" sale del **archivo de matriculados de ese periodo**. Si el periodo no tiene matriculados, solo aparece el promedio del archivo. Si una prueba no tiene archivo en el periodo, dice **"A la espera"** cuando ese periodo todavía se puede cargar (el actual o el anterior) y **"Sin datos"** en los periodos más viejos; si el programa no aparece, **"Sin resultados"**.

Filtra por Año y Periodo, y busca el programa por su nombre. **Pulsa el nombre de un programa** para ver su detalle: una gráfica con una línea por prueba y una tabla periodo a periodo. **Atrás** del navegador o **← Todos los programas** vuelve a la lista.

En el detalle de un programa, **Ver sus estudiantes** abre la lista de Por estudiante con los estudiantes de ese programa.

### Por estudiante

**Trazabilidad → Por estudiante** muestra cuánto sacó un estudiante en cada prueba hasta el semestre que cursa.

1. **La lista** muestra a todos los estudiantes, de 25 en 25, como Progreso por programa: nombre y documento, programa, semestre actual y una columna por prueba (M1, M2, CORHUILA y M3) con su promedio y periodo, o su estado si no la presentó. Pasa de página con las **flechas ‹ ›** a los lados de la tabla; te acompañan al bajar por la lista.
   - Salen **primero los de pruebas más recientes** (2026-2, luego 2026-1 y así hacia atrás).
   - **Buscar** por nombre, documento o correo (al menos 3 letras) y filtrar por **Programa**, **Año** y **Periodo**. Con año o periodo quedan los que tienen alguna prueba en él; por ejemplo, 2025-1 deja a los que presentaron (o tienen registro de) alguna prueba en ese periodo. **Ver todos** quita los filtros.
   - **Prueba y Estado:** elige una prueba (ESE M1, ESE M2, CORHUILA o ESE M3) y si **presentó**, **no presentó** o **todavía no le toca**. Por ejemplo, CORHUILA + No presentó deja a los que debían presentar CORHUILA y no lo hicieron. "No presentó" incluye "Sin registro" (ya le tocaba y no hay registro), así que en el histórico conviene elegir también el periodo. Aquí solo están los estudiantes que aparecen en algún archivo; los matriculados que nunca presentaron nada están en Participación → Estudiantes que no presentaron.
   - **Si no encuentras a alguien**, en lugar de la tabla sale un aviso grande que explica por qué puede pasar, con el botón **Buscarlo en Participación**: te lleva a la lista de quienes no presentaron con tu búsqueda ya escrita.
2. **Pulsa su nombre.** Arriba ves su documento, su programa, su **semestre actual** (del archivo de matriculados más reciente) y la **siguiente prueba** que le toca.
3. **Las cuatro etapas** (M1, M2, CORHUILA y M3) dicen su estado:

| Estado | Qué quiere decir |
|---|---|
| Presentada | La presentó; se ve su promedio y el periodo. |
| No presentó | Aparece en el archivo, pero no la presentó. |
| Sin registro | Por su semestre ya le tocaba y no hay ningún registro. |
| Le toca ahora | Es la de su semestre actual. |
| Más adelante | Le toca en un semestre posterior. |

4. **Debajo**, una gráfica con su promedio en cada prueba y la tabla con **cada evaluación**: periodo, prueba y **momento**, semestre en que la presentó, programa, promedio, nivel y las 4 competencias con su nivel. Si la prueba no traía el semestre, se toma de matriculados de ese periodo y se marca "matriculados".

El momento es de cada evaluación. Por ejemplo, alguien puede tener un Momento 3 en 2024 y estar hoy en semestre 6: la tabla muestra las dos cosas tal como están en los archivos.

También llegas aquí desde **Estudiantes** (pulsando el nombre) y desde el detalle de un programa.

El **decano** y el **director de programa** entran directo aquí y solo ven sus programas. Si aún no hay archivos, la pantalla avisa que se espera al director de currículo. Si la cuenta no tiene programas asignados, hay que pedírselos al administrador.

## 6. Módulo ESE (histórico)

ESE y CORHUILA se ven igual: **Filtros**, **Resumen** con la gráfica por competencia y **Programas**. Solo cambian los datos.

- **Filtros:** Año, Periodo ("Todo el año" para ver el año completo), Momento y Asignatura (Global o una competencia).
  - Al entrar se ve el periodo más reciente.
  - Al cambiar de año se elige su periodo más reciente.
  - Al cambiar de año o de periodo, el momento vuelve a "Todos".
  - **Asignatura** no vuelve a cargar los datos: resalta esa competencia en la gráfica y cambia el valor de las tarjetas.
  - **Restablecer** vuelve al último periodo y a Global.
- **Resumen:** promedio general, nivel promedio, **Presentaron** ("de N habilitados") y **Faltaron por presentar**, y las barras de las 4 competencias con la más baja marcada. Habilitados son todos los del archivo de la prueba en ese periodo, presentaran o no.
- **TD PROGRAMAS:** tarjetas de los programas, seis por página. Pulsa una para abrir su detalle.
- **Abrir un programa:** muestra sus estudiantes, con búsqueda por nombre.
- **Abrir un estudiante:** muestra su historial (último intento, evolución y puntaje por asignatura), con los filtros que estén activos.

## 7. Módulo CORHUILA

### Filtros

Son los mismos que en ESE:

| Filtro | Qué hace |
|---|---|
| Año y Periodo | Solo ofrecen los periodos que tienen archivo de CORHUILA. Al entrar se ve el más reciente. No hay "Todo el año": cada archivo es de un periodo. |
| Momento | Fijo en **Momento único (CORHUILA)**: la prueba se aplica una vez por periodo. |
| Asignatura | Global o una competencia. Resalta esa competencia en la gráfica y cambia el valor de las tarjetas. |

**Restablecer** vuelve al periodo más reciente y quita la asignatura, el programa, el semestre y la búsqueda. Debajo de los filtros se ve un resumen de lo que está activo.

### Vista general

- **Resumen:** promedio general, nivel promedio, **Presentaron** ("de N habilitados") y **Faltaron por presentar**, y las barras de las 4 competencias con la más baja marcada. Los habilitados coinciden con las filas de la lista de estudiantes.
- **Programas:** tarjetas de seis en seis. Pulsa una para entrar a su detalle.

### Detalle de un programa

Se abre al pulsar la tarjeta del programa. Muestra:
- sus indicadores;
- su gráfica por competencia;
- la tabla con **solo sus estudiantes**.

Para volver, pulsa **← Todos los programas** o el botón **Atrás** del navegador.

### Resultados por estudiante

En la cabecera de la tabla:
- **Semestre:** el semestre en el que está el estudiante (sale de matriculados). "Sin semestre" son los que no están en matriculados. También cambia el resumen y las tarjetas, y lo indica en la línea del resumen.
- **Buscar estudiante:** por **nombre**, **documento**, **correo** o **programa**. Cada palabra puede estar en un dato distinto: "ana sistemas" encuentra a Ana en Ingeniería de Sistemas.

Una fila por estudiante y programa, de 25 en 25, con **Anterior** y **Siguiente**:
- nombre y correo;
- documento con su tipo (por ejemplo `C 1075…`), programa y semestre;
- nivel general;
- puntaje de Lectura, Ciudadanas, Cuantitativo e Inglés, y su promedio.

Quien está en **dos programas** aparece una vez por cada uno: su resultado cuenta en los dos.

La búsqueda solo cambia la tabla. Los indicadores y la gráfica siguen el programa y el semestre elegidos.

### Sin programa

Son estudiantes de CORHUILA que no se encontraron en **matriculados** del periodo (ni por documento, ni por nombre completo con uno de sus correos) ni en ESE. Para asignarles el programa:
1. Elige el programa en la fila del estudiante.
2. Pulsa **Guardar**.
3. El estudiante sale de la lista y sus resultados pasan a ese programa.

La asignación manual **manda sobre todo lo demás**.

- **Recalcular cruce:** vuelve a buscar a todos en matriculados y en ESE. Úsalo después de subir un ESE nuevo. Al subir matriculados se recalcula solo.
- **Subir Excel de CORHUILA:** te lleva a Importar Excel con la prueba ya elegida.

## 8. Estudiantes

Lista a **todos los estudiantes de los Excel** (ESE y CORHUILA juntos), en **5 grupos**: Nivel 1, Nivel 2, Nivel 3, Nivel 4 y Sin resultado.

- **Periodo:** Año → Periodo. Al entrar se ve el periodo actual.
  - En ese modo, cada estudiante aparece con el nivel que tuvo **en ese periodo**.
  - La opción **"Todo el histórico"** (al final de la lista de años) muestra a todos, cada uno con el nivel de su periodo más reciente con puntajes.
- **Pulsar un grupo** deja la lista solo con ese nivel, **sin cambiar el periodo**. Pulsarlo otra vez muestra todos; también sirve **Ver todos los niveles**.
- Si cambias de año o de periodo con un nivel elegido y ese nivel no tiene a nadie en el periodo nuevo, la lista pasa sola al primer nivel que sí tenga. Si ningún nivel tiene registros, dice que ese periodo no tiene registros.
- **Búsqueda** por nombre, documento o correo, y filtro por **Programa**.
- El **decano** y el **director de programa** solo ven a los estudiantes de sus programas; los grupos, el filtro de programa y los totales cuentan solo a esos.
- **Cada fila** trae el nombre y correo, documento con su tipo (por ejemplo `C 1075…`), programa, nivel general, nivel por competencia, promedio y "Según" (el periodo y la prueba de los que sale el nivel). En los **Sin resultado**, "Según" dice qué prueba no presentó y en qué periodo, por ejemplo "No presentó CORHUILA · 2026-2" o "No presentó ESE M1 · 2026-1".
- Quien está matriculado en **dos programas** aparece **dos veces**, con los mismos datos y el mismo nivel; solo cambia el programa.
- La lista va de 50 en 50, con **Anterior** y **Siguiente**.

## 9. Cursos

La estructura es **Nivel → Curso → Estudiantes**. Cada nivel puede tener un curso para cada materia.

### Crear un curso

1. Completa: **Nivel**, **Materia evaluada**, **Nombre del curso**, **Descripción** (qué se trabaja) y **Metodología** (cómo se trabaja). La descripción y la metodología necesitan al menos 10 caracteres.
2. Pulsa **Crear curso**. El nivel del curso se abre solo.

No se puede repetir el mismo nombre en el mismo nivel y materia. El mismo nombre sí vale en otra materia o en otro nivel.

### Agregar estudiantes

1. Arriba, en **"Agregar estudiantes según el nivel del periodo"**, elige el periodo. Por defecto es el último; también está "Todo el histórico".
2. En el curso, pulsa **Agregar estudiantes**. Se inscriben **todos los que tienen el nivel del curso en su materia**.
   - Ejemplo: **Inglés de Nivel 1** recibe a los que tienen **A1 en Inglés**, aunque su nivel general sea otro.
   - Si lo pulsas otra vez, solo agrega a los que falten.
3. Al abrir un nivel ves cuántos estudiantes tienen ese nivel en cada materia, así sabes cuántos va a recibir cada curso.

### Ver y ajustar los estudiantes

- **Ver estudiantes** muestra nombre, correo, documento, programa, el nivel y periodo con los que se inscribió, y su nivel actual en la materia.
- **Quitar** saca a un estudiante del curso. El sistema pide confirmación.

### Eliminar un curso

- **Eliminar** pide confirmación en una ventana que muestra el curso, la materia, el nivel y los estudiantes.
- La eliminación es **lógica**: el curso se guarda con sus estudiantes y queda registrado quién lo eliminó.
- **Solo el administrador** puede habilitarlo de nuevo. Si necesitas recuperarlo, pídeselo.

## 10. Mi perfil

Puedes cambiar tu **nombre completo** y tu **correo**. Pulsa **Guardar cambios**.

### Cambiar la contraseña

Por seguridad, la contraseña no se cambia directamente en la aplicación: se hace con un **código que llega a tu correo registrado**.

1. En **Mi perfil**, en "Cambiar contraseña", pulsa **Enviarme un código**. Si no puedes entrar, usa **¿Olvidaste tu contraseña?** en la pantalla de inicio de sesión y escribe tu correo.
2. Revisa tu correo (también el de no deseado): llega un **código de 6 dígitos** que vence en **15 minutos**.
3. Escríbelo y pulsa **Confirmar código**.
4. Escribe tu contraseña nueva dos veces (al menos 12 caracteres) y pulsa **Guardar contraseña**.
5. Se cierran todas tus sesiones: entra de nuevo con la contraseña nueva.

- Si el correo no está registrado, la pantalla lo dice y no envía nada: revisa que esté bien escrito o pídele ayuda al administrador.
- Si no llega, pulsa **Enviar otro código** (pasado un minuto). El código anterior deja de servir.
- Con 5 intentos fallidos el código ya no sirve: pide otro.
- El administrador también puede ayudarte desde su pantalla: te llega el mismo código al correo, se lo dictas y él pone la contraseña nueva. Díctale el código solo al administrador.

## 11. Confirmaciones

Antes de eliminar o quitar algo, el sistema muestra una ventana con los datos de lo que vas a cambiar:

| Botón | Significado |
|---|---|
| **Rojo** | Eliminar o quitar. |
| **Verde** | Habilitar o restaurar (solo administrador). |
| **Cancelar**, **Esc** o un clic fuera de la ventana | Cierra sin hacer nada. |

## 12. Preguntas frecuentes

| Pregunta | Respuesta |
|---|---|
| En Importar Excel no aparece un periodo viejo (por ejemplo, 2025-1). | Es a propósito: solo se puede subir el periodo actual o el anterior, para no mezclar archivos de otros años. |
| Una mitad del dashboard dice "A la espera del archivo". | Esa prueba aún no tiene archivo en ese periodo, y el periodo todavía se puede cargar. Si dice "Sin datos en este periodo", ese archivo nunca se cargó. |
| Un estudiante de CORHUILA aparece "Sin programa". | No se encontró en matriculados del periodo ni en ESE. Asígnale el programa en el módulo CORHUILA, o pulsa "Recalcular cruce" después de subir un ESE nuevo. Si falta el archivo de matriculados del periodo, pídeselo al administrador. |
| Un estudiante aparece dos veces en Estudiantes o en CORHUILA. | Está matriculado en dos programas. Su resultado cuenta en los dos; los registros solo difieren en el programa. |
| No encuentro a un estudiante en CORHUILA. | Escribe solo una parte: el documento, el correo o el nombre y un apellido. Revisa también que el filtro de Programa o Semestre no lo esté dejando fuera, o pulsa **Restablecer**. |
| ¿Por qué un estudiante está en Nivel 2 si en Inglés tiene B2? | El nivel general es el promedio de las 4 competencias. Para cursos de una materia se usa el nivel de esa materia. |
| Eliminé un curso por error. | Pídele al administrador que lo habilite en "Cursos eliminados". Vuelve con sus estudiantes. |
| El sistema me sacó a la pantalla de ingreso. | La sesión venció (8 horas). Entra de nuevo. |
