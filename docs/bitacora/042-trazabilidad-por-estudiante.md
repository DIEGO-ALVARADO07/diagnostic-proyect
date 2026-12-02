# 042. Trazabilidad por estudiante

**Fecha:** 2 de diciembre de 2026
**Fase:** Roles 3b
**Rama de código:** `dev` (commit `781b8be`)

## Por qué

El usuario pidió, dentro de Trazabilidad, otro menú para ver a cada estudiante: **cuánto sacó en cada prueba hasta el momento que esté cursando**.

Una regla que dejó clara: los momentos solo valen en cada evaluación, o al mostrar al estudiante uno por uno. Un estudiante puede tener un M3 en el histórico de ESE y hoy cursar el semestre 5, y no hay una lógica segura para "corregirlo". Por eso la pantalla muestra cada evaluación tal como viene, con su momento y el semestre en que la presentó.

## Qué cambió

### API

| Cambio | Detalle |
|---|---|
| `modules/excel/services/student_trace_service.py` | Reúne las filas de ESE (todo el histórico) y de CORHUILA (cada periodo) por `student_id`. Las filas de CORHUILA que no se cruzaron con un estudiante no aparecen. |
| Semestre de cada evaluación | El que trae la prueba (`SEMESTRE 6`); si no lo trae, el de matriculados de ese periodo (`semester_source`). |
| Semestre actual | El del archivo de matriculados activo más reciente donde está, buscado por documento con SHA-256. Con doble programa queda el primero del archivo. |
| Etapas | M1, M2, CORHUILA y M3, con los semestres del paso 3a. Estados: presentada, no presentó, sin registro (por su semestre ya le tocaba), le toca ahora o más adelante. Sin matriculados no se sabe su semestre, y lo que falta queda "sin registro". |
| Momento 4 | Las evaluaciones del histórico de 2024 salen en la lista, pero no son etapa. |
| `GET /excel/dashboard/trace/students` | Búsqueda (`view_programs`, con alcance). |
| `GET /excel/dashboard/trace/students/{student_id}` | Detalle (`view_programs`); `404` fuera del alcance. |
| `ProgramProgressService.sources` | Ahora es público y lo usan los dos servicios. |

No hay migraciones.

### Frontend

- **Menú:** Trazabilidad suma **Por estudiante** (vista `student_trace`).
- **Búsqueda:** nombre, documento o correo, con espera de 300 ms; o los estudiantes de un programa (`&program=ID`). Muestra hasta 50, avisa si hay más y deja quitar el filtro de programa.
- **Detalle** (`&student=ID`; Atrás del navegador vuelve):
  - documento, programa, semestre actual y siguiente prueba;
  - las 4 etapas con su color por estado;
  - la gráfica de su promedio en cada prueba (`shared/js/charts/trend.js`);
  - la tabla de evaluaciones con momento, semestre, programa, promedio, nivel y las 4 competencias con su nivel.
- **Enlaces:** en **Estudiantes**, el nombre lleva a su trazabilidad (con `view_programs`). En el detalle de un programa, **Ver sus estudiantes**.
- **`data.php`:** recursos `trace_search` y `trace_student` (`view_programs`).

## Verificación

- **Pruebas:** 214 pasan; antes eran 209. Las nuevas cubren:
  - el orden de las evaluaciones y el semestre del archivo o de matriculados;
  - las etapas según el semestre actual, también sin matriculados;
  - el Momento 4 fuera de las etapas;
  - la búsqueda con menos de 3 letras, por texto y por programa;
  - el alcance en la búsqueda y en el detalle;
  - el permiso de las rutas.
- `php -l` y `node --check` sin errores.
- **Datos reales:**
  - 3243 estudiantes, 174 de ellos con 3 o más pruebas.
  - La búsqueda tarda menos de 1 s y el detalle, unos 10 ms.
  - Aparece el caso que describió el usuario: un M3 en 2024 en semestre 7 y CORHUILA en 2026-2 en semestre 6, cada uno con su momento.
- **Navegador**, con cuentas de prueba:

  | Rol | Resultado |
  |---|---|
  | Superadmin | Desde el detalle de un programa, "Ver sus estudiantes" lista 107 y muestra 50. El detalle de un estudiante muestra semestre 6 (matriculados 2026-2), siguiente prueba M3, M1 "Sin registro", M2 presentada, CORHUILA "No presentó" y M3 "Más adelante". |
  | Decano | Menú con Progreso por programa y Por estudiante. La búsqueda solo encuentra estudiantes de sus 2 programas; otro programa devuelve 0 y el detalle de un estudiante ajeno, 404. |
  | Directivo | Busca a todos. En Estudiantes, los nombres son enlaces a Por estudiante. |

- **Limpieza:** las cuentas y la facultad de prueba se eliminaron con los servicios. `deletion_log` suma 4 registros, a nombre de "Limpieza de pruebas (Claude, paso 3b)".
