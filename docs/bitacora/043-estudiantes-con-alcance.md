# 043. Estudiantes con el alcance del decano y del director de programa

**Fecha:** 3 de diciembre de 2026
**Fase:** Roles 4
**Rama de código:** `dev` (commit `7a887f0`)

## Por qué

Según los roles definidos, el decano y el director de programa ven **Programas y Estudiantes** de sus programas. Programas, que hoy es Trazabilidad, ya filtraba desde los pasos 2 y 3. Estudiantes seguía cerrado: darles el permiso tal cual les habría mostrado a todos los estudiantes.

## Qué cambió

### API

| Cambio | Detalle |
|---|---|
| `StudentLevelsService.list(..., scope)` | Con alcance solo quedan las filas cuyo programa es de la cuenta: los conteos por nivel, la lista del filtro de programa y los totales salen ya filtrados. Quien tiene doble programa aparece solo en la fila de su programa. Un programa ajeno devuelve la lista vacía. |
| `GET /excel/dashboard/students` | Calcula el alcance de la cuenta (`program_scope`) y lo pasa. Para los demás roles no cambia nada. |
| Migración `0016_scoped_students` | Da `view_students` a `decano` y `director_programa`. `catalog.py` queda igual. |

El módulo de Cursos, que también usa la lista de estudiantes por nivel, no cambia: no recibe alcance.

### Frontend

- **Pantalla de inicio:** antes era la primera opción del menú. Con Estudiantes, al decano le habría quedado Manejo estudiantil (Estudiantes) antes que Trazabilidad. Ahora el inicio es el **Dashboard**; si la cuenta no lo tiene, **Progreso por programa**; si tampoco, la primera del menú.
- **Menú del decano y del director de programa:** **Manejo estudiantil** (Estudiantes), **Trazabilidad** (Progreso por programa y Por estudiante) y Mi perfil, todo con solo sus programas. Al entrar se abre Progreso por programa.
- En Estudiantes, el nombre lleva a Por estudiante, que también respeta su alcance.

**No cambia:** Dashboard, ESE, CORHUILA y Cursos siguen cerrados para ellos, porque esas pantallas no filtran por programa.

## Verificación

- **Pruebas:** 216 pasan; antes eran 214. Las nuevas cubren:
  - el alcance en la lista (filas, programas del filtro, conteos, programa ajeno y cuenta sin programas);
  - los permisos del decano y del director;
  - la cadena de migraciones con `0016`;
  - el catálogo frente a `0014` + `0015` + `0016`.
- `php -l` sin errores.
- **MySQL local:** respaldo `antes-0016` y migración `0016` aplicada.
- **Navegador**, con cuentas de prueba:

  | Cuenta | Entra a | Estudiantes |
  |---|---|---|
  | Decano (Administración Comercial y Energías Renovables) | Progreso por programa | 204 en el histórico, el filtro solo con sus 2 programas; otro programa → 0. |
  | Director de programa (Negocios Internacionales) | Progreso por programa | 430 en el histórico, el filtro solo con su programa. |
  | Superadmin | Dashboard | 3245, sin cambios. |

- **Limpieza:** las cuentas y la facultad de prueba se eliminaron con los servicios. `deletion_log` suma 4 registros, a nombre de "Limpieza de pruebas (Claude, paso 4)".
